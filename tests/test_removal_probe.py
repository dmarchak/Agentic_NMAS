"""`scripts/nmas-removal-probe`: the instrument that decides which removal
shapes Mode B may send (the operator: ask the platform, because this is
where being wrong destroys configuration). Its device run is the operator's;
what is tested here is what it would do and how it reads what it sees.
"""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys

import pytest

from modules.nsot import removal as RM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "nmas-removal-probe")
R2 = open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "r2.cfg"),
          encoding="utf-8").read()


def _probe():
    loader = importlib.machinery.SourceFileLoader("nmas_removal_probe", SCRIPT)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


P = _probe()


class TestEveryShapeIsProbed:
    def test_the_exemplars_and_the_shapes_are_one_set(self):
        """Both directions: a shape with no exemplar could never be measured,
        so never removed; an exemplar with no shape measures nothing Mode B
        uses."""
        assert set(P.EXEMPLARS) == {s.key for s in RM.SHAPES}
        assert len(P.EXEMPLARS) >= 11, "a floor: 11 less logging-buffered, plus the list-form ACL"

    def test_each_exemplar_is_an_instance_of_its_shape(self):
        for key in P.EXEMPLARS:
            for ex in P.plan_for(key):
                unit = ex["unit"]
                kind = next(s.kind for s in RM.SHAPES if s.key == key)
                shape = RM.shape_for(unit["chain"], unit["line"], kind)
                assert shape is not None and shape.key == key, (key, unit)

    def test_the_scratch_touches_no_management_path_and_no_account(self):
        for key in P.EXEMPLARS:
            for ex in P.plan_for(key):
                text = " ".join(ex["setup"] + ex["program"] + ex["teardown"])
                assert "username" not in text and "line vty" not in text, key
                assert "10.255." not in text, "documentation addresses only (RFC 5737)"

    def test_lab_10s_ospf_authentication_and_network_shapes_are_probed(self):
        """C2373 (H11): R3's heal and V1 undo OSPF authentication and `network` lines, so each
        is a shape with a scratch exemplar, and the device's encrypted key form (`md5 7 …`) is
        the same shape as the typed one."""
        for key in ("interface.ospf-authentication", "interface.ospf-message-digest-key",
                    "ospf.network"):
            assert key in P.EXEMPLARS and P.plan_for(key), key
        loop = ["interface Loopback199"]
        assert RM.shape_for(loop, " ip ospf authentication message-digest",
                            "leaf").key == "interface.ospf-authentication"
        assert RM.shape_for(loop, " ip ospf message-digest-key 1 md5 7 0822455D0A16",
                            "leaf").key == "interface.ospf-message-digest-key"
        assert RM.shape_for(["router ospf 1"], " network 192.0.2.0 0.0.0.255 area 0",
                            "leaf").key == "ospf.network"
        for ex in P.plan_for("ospf.network"):
            assert ex["teardown"] == ["no router ospf 9199"], "the scratch process, never the live"

    def test_the_numbered_acl_program_is_the_one_suspected_of_deleting_the_list(self):
        (ex,) = P.plan_for("global.numbered-acl-entry")
        assert ex["program"] == ["no access-list 97 permit 192.0.2.1"]
        assert len(ex["setup"]) == 2, "a second entry, so the probe can SEE it go"


class TestTheClassifier:
    UNIT = {"chain": ["interface Loopback199"], "line": " load-interval 30"}
    WITH = R2 + "interface Loopback199\n load-interval 30\n description keep\n"

    def test_exactly_the_line_gone_is_exact(self):
        after = R2 + "interface Loopback199\n description keep\n"
        assert P.classify(self.WITH, after, self.UNIT)["result"] == "exact"

    def test_more_gone_is_broader_and_names_it(self):
        out = P.classify(self.WITH, R2, self.UNIT)
        assert out["result"] == "broader" and "description keep" in out["detail"]

    def test_something_new_is_different(self):
        after = R2 + "interface Loopback199\n description keep\nno logging buffered\n"
        out = P.classify(self.WITH, after, self.UNIT)
        assert out["result"] == "different" and "no logging buffered" in out["detail"]

    def test_the_line_still_there_is_incomplete(self):
        assert P.classify(self.WITH, self.WITH, self.UNIT)["result"] == "incomplete"

    def test_a_device_error_is_refused(self):
        out = P.classify(self.WITH, self.WITH, self.UNIT, "% Invalid input detected")
        assert out["result"] == "refused"

    def test_a_numbered_named_acl_entry_is_found_as_printed(self):
        config = R2 + "ip access-list extended NMASPROBE\n 10 permit ip host 192.0.2.1 any\n"
        unit = {"chain": ["ip access-list extended NMASPROBE"],
                "line": " permit ip host 192.0.2.1 any", "match_in_readback": True}
        assert P._locate(unit, config)["line"] == " 10 permit ip host 192.0.2.1 any"


class TestTheScriptItself:
    def test_the_dry_run_connects_to_nothing_and_prints_every_shape(self):
        out = subprocess.run([sys.executable, SCRIPT], capture_output=True, text=True,
                             timeout=60, cwd=ROOT)
        assert out.returncode == 0, out.stderr
        assert out.stdout.startswith("DRY RUN: nothing connects")
        for key in P.EXEMPLARS:
            assert key in out.stdout

    def test_apply_needs_an_accountable_person(self):
        out = subprocess.run([sys.executable, SCRIPT, "--apply", "--list", "Lab",
                              "--device", "r2"], capture_output=True, text=True,
                             timeout=60, cwd=ROOT)
        assert out.returncode == 1 and "--actor" in out.stdout

    def test_a_device_the_lab_declares_never_probe_is_refused_before_anything_connects(self):
        """C2461: s3 (lab/never-probe.json) is refused by the one never-probe check every
        probe asks, before the list is read or a session opens."""
        out = subprocess.run([sys.executable, SCRIPT, "--apply", "--list", "Lab",
                              "--device", "s3", "--actor", "op@example.invalid"],
                             capture_output=True, text=True, timeout=60, cwd=ROOT)
        assert out.returncode == 1, out.stdout + out.stderr
        assert "REFUSED: --device s3 is declared never-probe in lab/never-probe.json" in \
            out.stdout, out.stdout

    def test_it_never_saves(self):
        src = open(SCRIPT, encoding="utf-8").read()
        body = src[src.index("def main"):]
        assert "save_config" not in body and "write memory" not in body


class TestTheChangeShapes:
    """C531 part 1 (the operator, 2026-10-06): the lines a change commonly adds, so undoing
    it is one action. Each is measured before anything is allowed; r2's real golden is the
    device config the preconditions read (it runs RIP and IPv6, and redistributes no static
    route)."""

    KEYS = ("ospf.max-metric", "ospfv3.max-metric", "rip.offset-list", "interface.ospf-cost",
            "interface.ipv6-ospf-cost", "interface.ipv6-rip-default-originate",
            "interface.shutdown", "global.ip-route", "global.ipv6-route")

    def test_each_shape_is_probed_and_recorded_or_said_unmeasured(self):
        """After the operator's runs (r2, s1, 2026-10-07): every shape is probed, and on each
        platform it is either RECORDED from a run or listed unmeasured with its reason."""
        rec = RM.measured()
        for key in self.KEYS:
            assert key in P.EXEMPLARS and P.plan_for(key), key
            for dialect in ("cisco_iosxe", "cisco_ios"):
                row = rec["by_dialect"].get(dialect, {}).get(key)
                why = rec["unmeasured"].get(dialect, {}).get(key)
                assert (row and row["device"] and row["at"]) or (why and why["reason"]), \
                    (dialect, key)

    def test_every_max_metric_form_is_removed_by_its_bare_negation(self):
        """Measured on r2 and s1 (2026-10-07): `no max-metric router-lsa external-lsa` removes
        only the option and leaves `max-metric router-lsa`. So every form is removed by the
        bare `no max-metric router-lsa`; OSPFv3's own record (exact as `no <line>`) keeps
        its form."""
        for form in ("max-metric router-lsa", "max-metric router-lsa on-startup 300",
                     "max-metric router-lsa external-lsa include-stub summary-lsa"):
            assert RM.negation_program([{"chain": ["router ospf 1"], "line": " " + form}]) == \
                ["router ospf 1", " no max-metric router-lsa", "exit"], form
        assert RM.negation_program([{"chain": ["ipv6 router ospf 1"],
                                     "line": " max-metric router-lsa external-lsa"}]) == \
            ["ipv6 router ospf 1", " no max-metric router-lsa external-lsa", "exit"]

    def test_a_rejected_command_is_unsupported_and_any_other_failure_is_failed(self):
        assert P.setup_result("ConfigInvalidException: Invalid input detected at command: "
                              "ipv6 router ospf 9199") == "unsupported"
        assert P.setup_result("ReadTimeout: no prompt") == "failed"
        assert P.setup_result("") == "failed"
        assert "unsupported" in P.RECORDED and "failed" not in P.RECORDED

    def test_a_teardown_never_removes_a_stanza_the_device_had(self):
        """The operator's question (2026-10-07): the scratch RIP cases tear down with `no
        router rip`. They run only where the start config has no `router rip`; independently,
        a teardown line removing a global stanza the device had BEFORE the exemplar is
        refused, never sent."""
        scratch = [x for x in P.plan_for("rip.offset-list") if x["absent"]]
        assert scratch and all("no router rip" in x["teardown"] for x in scratch)
        for ex in scratch:
            assert P.unsafe_teardown(ex["teardown"], R2) == ["no router rip"]
            assert P.unsafe_teardown(ex["teardown"], "hostname x\n") == []
        live, = [x for x in P.plan_for("rip.offset-list") if x["live"] == "rip"]
        assert P.unsafe_teardown(live["teardown"], R2) == []
        loop = P.plan_for("interface.shutdown")[0]
        assert P.unsafe_teardown(loop["teardown"], R2) == [], "Loopback199 is the probe's own"

    def test_every_max_metric_form_is_its_shape(self):
        for form in ("max-metric router-lsa", "max-metric router-lsa on-startup 300",
                     "max-metric router-lsa external-lsa include-stub summary-lsa"):
            shape = RM.shape_for(["router ospf 1"], " " + form, "leaf")
            assert shape is not None and shape.key == "ospf.max-metric", form
        assert RM.shape_for(["ipv6 router ospf 1"], " max-metric router-lsa",
                            "leaf").key == "ospfv3.max-metric"
        assert RM.shape_for(["router rip"], " offset-list 0 out 10 GigabitEthernet3",
                            "leaf").key == "rip.offset-list"

    def test_a_live_rip_is_measured_only_when_asked_and_a_scratch_only_without_one(self):
        live, = [x for x in P.plan_for("rip.offset-list") if x["live"] == "rip"]
        scratch = [x for x in P.plan_for("rip.offset-list") if x["absent"]]
        why = P.skip_reason(live, "", False, R2, allow_live_rip=False)
        assert "LIVE RIP process" in why and "--allow-live-rip" in why
        assert P.skip_reason(live, "", False, R2, allow_live_rip=True) == ""
        for ex in scratch:
            assert "IOS allows only one" in P.skip_reason(ex, "", False, R2)
            assert P.skip_reason(ex, "", False, "hostname x\n") == ""
        # The live form never offsets a route the device advertises: only Loopback199.
        assert all("Loopback199" in line for line in live["setup"] if "offset-list" in line)

    def test_a_static_route_is_not_added_where_statics_are_redistributed(self):
        for ex in P.plan_for("global.ip-route"):
            assert P.skip_reason(ex, "", False, R2) == ""
            redistributing = R2 + "router ospf 1\n redistribute static subnets\n"
            assert "redistributes static routes" in P.skip_reason(ex, "", False, redistributing)
            assert " Null0" in ex["setup"][0] and "192.0.2." in ex["setup"][0]

    def test_a_needed_feature_missing_is_not_measured(self):
        ex = P.plan_for("global.ipv6-route")[0]
        assert P.skip_reason(ex, "", False, "hostname x\n") == \
            "not measured: this device has no `ipv6 unicast-routing`"

    def test_a_vlan_is_measured_only_where_vlans_are_configuration(self):
        """C1691: a VLAN is a configuration line only under VTP transparent; elsewhere it is
        not measured, and its scratch VLAN is one no port uses, removed by the removal."""
        for key, vid in (("global.vlan", 998), ("global.vlan-unnamed", 997)):
            ex = P.plan_for(key)[0]
            assert P.skip_reason(ex, "", False, "hostname x\nvtp mode transparent\n") == ""
            assert P.skip_reason(ex, "", False, "hostname x\n") == \
                "not measured: this device has no `vtp mode transparent`"
            assert ex["unit"] == {"chain": [], "line": f"vlan {vid}"} and ex["teardown"] == []
            # A real VLAN with the scratch's number is never changed (the review of C1691).
            assert P.skip_reason(ex, "", False, f"vtp mode transparent\nvlan {vid} \n") == (
                f"not measured here: this device already has its scratch `vlan {vid}`, and "
                "the probe never changes a real one")
            assert P.skip_reason(ex, "", False, f"vtp mode transparent\nvlan {vid}0\n") == ""

    def test_options_displayed_in_another_order_are_found_as_displayed(self):
        config = R2 + ("router ospf 9199\n router-id 192.0.2.199\n"
                       " max-metric router-lsa external-lsa include-stub summary-lsa\n")
        unit = {"chain": ["router ospf 9199"],
                "line": " max-metric router-lsa include-stub summary-lsa external-lsa",
                "any_order": True}
        assert P._locate(unit, config)["line"] == \
            " max-metric router-lsa external-lsa include-stub summary-lsa"
        assert P._locate(dict(unit, any_order=False), config) is None


class TestALiveProcessIsNotAScratch:
    """The operator (2026-09-28): IOS allows one `router bgp`, so the BGP
    shape either adds a neighbour to the device's LIVE process or cannot be
    measured, and each must be stated rather than discovered."""

    (EX,) = P.plan_for("bgp.neighbor-remote-as", "router bgp 65001")

    def test_it_runs_in_the_devices_own_process_and_only_when_asked(self):
        assert self.EX["setup"][0] == "router bgp 65001" and self.EX["live"]
        why = P.skip_reason(self.EX, "router bgp 65001", allow_live_bgp=False)
        assert "LIVE BGP process (router bgp 65001)" in why and "--allow-live-bgp" in why
        assert P.skip_reason(self.EX, "router bgp 65001", allow_live_bgp=True) == ""

    def test_no_bgp_is_not_measured_never_refused(self):
        why = P.skip_reason(self.EX, "", allow_live_bgp=True)
        assert why.startswith("not measured: this device runs no BGP")

    def test_the_dry_run_names_the_live_process_not_a_made_up_as(self):
        out = subprocess.run([sys.executable, SCRIPT, "--shape", "bgp.neighbor-remote-as"],
                             capture_output=True, text=True, timeout=60, cwd=ROOT)
        assert "LIVE: runs only with --allow-live-bgp" in out.stdout
        assert "its LIVE process" in out.stdout and "65000" not in out.stdout

    def test_what_the_run_could_not_ask_never_enters_the_platform_record(self):
        rows = {"a": {"result": "exact", "detail": "", "device": "r3", "at": "t"},
                "b": {"result": "unmeasured", "detail": "not measured: x", "device": "r3", "at": "t"},
                "c": {"result": "failed", "detail": "the scratch did not land", "device": "r3",
                      "at": "t"},
                "d": {"result": "broader", "detail": "also removed: y", "device": "r3", "at": "t"}}
        rec = P.report(rows, "cisco_iosxe")
        assert set(rec["by_dialect"]["cisco_iosxe"]) == {"a", "d"}
        assert set(rec["full"]) == {"a", "b", "c", "d"}

    def test_exact_only_if_every_example_was(self):
        assert P.fold([{"result": "exact"}, {"result": "unmeasured"}]) == "unmeasured"
        assert P.fold([{"result": "exact"}, {"result": "broader"}]) == "broader"
        assert P.fold([{"result": "exact"}, {"result": "exact"}]) == "exact"



class TestTheFirstRealRun:
    """s4, 2026-09-29: removing `logging buffered 16001` left
    `no logging buffered`, and the repair could not undo it."""

    S4 = open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "s4.cfg"),
              encoding="utf-8").read()
    UNIT = {"chain": [], "line": "logging buffered 16001"}

    def test_a_no_form_left_behind_is_overrides_default_not_different(self):
        out = P.classify(self.S4 + "logging buffered 16001\n",
                         self.S4 + "no logging buffered\n", self.UNIT)
        assert out == {"result": "overrides_default", "detail": "appeared: no logging buffered"}

    def test_an_unrelated_line_appearing_is_still_different(self):
        out = P.classify(self.S4 + "logging buffered 16001\n",
                         self.S4 + "no ip domain lookup\n", self.UNIT)
        assert out["result"] == "different"

    def test_the_repair_sees_the_line_the_residue_calculation_now_sees_too(self):
        """s4 carries `no logging console`, and the setting key reduced both it
        and `no logging buffered` to `logging` (C193): the residue calculation
        offered NOTHING, which is what the first run's repair acted on. Fixed
        2026-09-29: the leftover is residue, offered, and refused by the
        measured gate with its reason, never invisible. The repair's plain
        difference still agrees."""
        now = self.S4 + "no logging buffered\n"
        offered = RM.candidates(self.S4, now)
        assert [c["line"] for c in offered] == ["no logging buffered"], offered
        (unit,) = RM.removable(self.S4, now, mgmt_ip="10.255.1.14", dialect="cisco_ios")
        assert "no measured shape covers this line" in unit["why_not"]
        assert P.extras(self.S4, now) == [{"chain": [], "line": "no logging buffered"}]

    def test_logging_buffered_is_retired_from_the_probe(self):
        assert "global.logging-buffered" not in P.EXEMPLARS

    def test_the_run_repairs_with_the_plain_difference(self):
        """The seam: `extras` is right only if the put-back calls it. The scratch left
        `no logging buffered`, which no shape covers, and it's still taken away."""
        dev = _Device("hostname edge1\nlogging buffered 8192\n")
        before = dev.read()
        dev.lines = ["hostname edge1", "no logging buffered"]
        restore, damaged = P.put_back("x", before, [], dev.read, dev.send)
        assert restore["extras_sent"] == ["logging buffered"], restore
        assert restore["readded"] == ["logging buffered 8192"], restore
        assert damaged is None and dev.read() == before


class TestWhatTheDeviceDisplays:
    """r3 (IOS-XE), 2026-09-29: both ACL shapes came back "did not land". The
    named one because `plan_for` dropped the example's read-back matching (a
    seam: the locator's test set the flag by hand); the numbered one because
    IOS-XE shows `access-list 97 permit X` as `ip access-list standard 97` /
    ` 10 permit X`, a form nothing looked for."""

    R3 = open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "r3.cfg"),
              encoding="utf-8").read()
    XE = R3 + ("ip access-list extended NMASPROBE\n 10 permit ip host 192.0.2.1 any\n"
               " 20 permit ip host 192.0.2.2 any\nip access-list standard 97\n"
               " 10 permit 192.0.2.1\n 20 permit 192.0.2.2\n")

    def test_the_example_reaches_the_locator_with_its_matching_intact(self):
        """The seam, through `plan_for`, the path the run takes."""
        (ex,) = P.plan_for("named-acl.entry")
        assert P._locate(ex["unit"], self.XE) == {
            "chain": ["ip access-list extended NMASPROBE"],
            "line": " 10 permit ip host 192.0.2.1 any"}

    def test_a_numbered_entry_typed_at_the_top_is_found_in_list_form(self):
        (ex,) = P.plan_for("global.numbered-acl-entry")
        found = P._locate(ex["unit"], self.XE)
        assert found == {"chain": ["ip access-list standard 97"], "line": " 10 permit 192.0.2.1"}
        assert P.located_key(found, self.XE) == "numbered-acl.list-entry", \
            "filed under the shape Mode B would classify the displayed line as"
        assert RM.negation_program([found]) == ["ip access-list standard 97",
                                                " no 10 permit 192.0.2.1", "exit"]

    def test_a_list_form_entry_shown_at_the_top_is_found_too(self):
        """The reverse, IOS's display: typed in list form, shown as a top line."""
        (ex,) = P.plan_for("numbered-acl.list-entry")
        shown = R2_WITH = R2 + "access-list 96 permit 192.0.2.1\naccess-list 96 permit 192.0.2.2\n"
        found = P._locate(ex["unit"], shown)
        assert found == {"chain": [], "line": "access-list 96 permit 192.0.2.1"}
        assert P.located_key(found, R2_WITH) == "global.numbered-acl-entry"

    def test_not_there_in_any_form_is_none_and_the_evidence_is_kept(self):
        (ex,) = P.plan_for("named-acl.entry")
        assert P._locate(ex["unit"], self.R3) is None
        added = P.setup_added(self.R3, self.XE)
        assert "ip access-list extended NMASPROBE >  10 permit ip host 192.0.2.1 any" in added

    def test_a_result_is_filed_under_the_shape_it_was_shown_as(self):
        results = {}
        P.file_results(results, "global.numbered-acl-entry", [
            {"result": "exact", "detail": "", "shown_as": "numbered-acl.list-entry",
             "sent_as": "global.numbered-acl-entry"}], device="r3", at="t", dialect="x")
        assert set(results) == {"numbered-acl.list-entry"}
        P.file_results(results, "global.logging-host", [
            {"result": "exact", "detail": "", "shown_as": "(no shape)"}], device="r3", at="t",
            dialect="x")
        assert results["global.logging-host"]["result"] == "unmeasured"

    def test_every_measured_example_keeps_what_its_setup_added(self):
        """C4516: a replacement is read from what the setup added, so a row that measured
        keeps it, as a row whose scratch did not land always did."""
        src = open(SCRIPT, encoding="utf-8").read()
        body = src[src.index("def main"):]
        assert body.count('"setup_added": setup_added(before, with_scratch)') == 2

    def test_a_second_group_in_one_direction_is_probed_after_the_first(self):
        """C4516: does the device replace an interface's group in a direction, or hold two?
        The example applies one list, then another in the same direction, and removes the
        second; its setup's read-back answers."""
        for key, first, second in (
                ("interface.ip-access-group", " ip access-group NMASPROBE6 in",
                 " ip access-group NMASPROBE6R in"),
                ("interface.ipv6-traffic-filter", " ipv6 traffic-filter NMASPROBE7 in",
                 " ipv6 traffic-filter NMASPROBE7R in")):
            (ex,) = [e for e in P.plan_for(key) if second in e["setup"]]
            assert ex["setup"].index(first) < ex["setup"].index(second), key
            assert ex["unit"]["line"] == second and ex["unit"]["chain"] == [P.LOOP], key
            assert ex["setup"][-2:] == [first, second], "both under the loopback, in order"

    def test_every_example_records_what_its_restore_sent(self):
        """C194: a clean end says whether the repair was needed."""
        dev = _Device("hostname edge1\nntp server 192.0.2.1\n")
        before = dev.read()
        dev.send(["ntp server 192.0.2.11"])
        clean, damaged = P.put_back("x", before, ["no ntp server 192.0.2.11"],
                                    dev.read, dev.send)
        assert clean == {"teardown": ["no ntp server 192.0.2.11"], "teardown_error": "",
                         "extras_sent": [], "readded": []} and damaged is None
        dev.send(["ntp server 192.0.2.11", "no ntp server 192.0.2.1"])
        needed, damaged = P.put_back("x", before, [], dev.read, dev.send)
        assert needed["extras_sent"] == ["no ntp server 192.0.2.11"], needed
        assert needed["readded"] == ["ntp server 192.0.2.1"] and damaged is None
        src = open(SCRIPT, encoding="utf-8").read()
        assert 'rows[-1]["restore"], damaged = put_back(' in src[src.index("def main"):]


class _Device:
    """A device as `put_back` and `observe` reach one: its lines, what each send was, and two
    families that keep one instance per address, a re-sent one replacing it (`ntp server`)
    or standing beside it (`ip route`)."""

    def __init__(self, config, deaf=()):
        self.lines = [ln for ln in config.splitlines() if ln.strip()]
        self.sent, self.deaf = [], set(deaf)

    def read(self):
        return "\n".join(self.lines) + "\n"

    def _drop(self, line):
        """*line* gone, a section with its own lines; an `ntp server` by its address, whatever
        its options."""
        def instance(ln):
            return ln.split()[:3] if ln.startswith("ntp server") else ln
        kept, inside = [], False
        for ln in self.lines:
            inside = inside if ln[0] == " " else instance(ln) == instance(line)
            if not inside:
                kept.append(ln)
        self.lines = kept

    def send(self, lines):
        self.sent.append(list(lines))
        for line in lines:
            if line in self.deaf:
                return "% Invalid input detected at '^' marker."
            if line == "logging buffered":
                self.lines = [ln for ln in self.lines if ln != "no logging buffered"]
            elif line.startswith("no "):
                self._drop(line[3:])
            else:
                if line.startswith("ntp server"):
                    self._drop(line)
                if line not in self.lines:
                    self.lines.append(line)
        return ""


class TestObserve:
    """C2215 and C1230: what the device does with a line it holds, sent again with another
    option, and what a new section prints by itself. Asked in the probe's own hold and record,
    and put back as an example is."""

    NTP, ROUTE = "reoption.ntp-server", "reoption.ip-route"

    def test_each_step_says_what_appeared_and_what_left(self):
        dev = _Device("hostname edge1\n")
        before = dev.read()
        got, damaged = P.observe([self.NTP], before, dev.read, dev.send)
        held, pushed = "ntp server 192.0.2.11", "ntp server 192.0.2.11 prefer"
        assert [(r["sent"], r["appeared"], r["gone"]) for r in got[self.NTP]["steps"]] == [
            ([held], [held], []),
            ([pushed], [pushed], [held]),
            ([held], [held], [pushed]),
            ([pushed], [pushed], [held]),
            (["no " + pushed], [], [pushed])]
        assert damaged is None and dev.read() == before

    def test_a_line_that_stands_beside_the_first_is_seen_and_put_back(self):
        dev = _Device("hostname edge1\n")
        before = dev.read()
        got, damaged = P.observe([self.ROUTE], before, dev.read, dev.send)
        steps = got[self.ROUTE]["steps"]
        assert steps[1]["gone"] == [] and len(steps[1]["appeared"]) == 1
        assert got[self.ROUTE]["restore"]["extras_sent"] == [
            "no ip route 192.0.2.128 255.255.255.192 Null0"]
        assert damaged is None and dev.read() == before

    def test_a_devices_own_line_is_never_touched(self):
        for config, name in (("ntp server 192.0.2.11 key 1\n", self.NTP),
                             ("router bgp 65001\n bgp log-neighbor-changes\n",
                              "print.router-bgp"),
                             ("router ospf 1\n redistribute static subnets\n", self.ROUTE)):
            dev = _Device(config)
            got, damaged = P.observe([name], dev.read(), dev.read, dev.send)
            assert got[name]["skipped"].startswith("not observed: this device already holds")
            assert dev.sent == [] and damaged is None, name

    def test_a_feature_the_device_lacks_is_said(self):
        assert "no `ipv6 unicast-routing`" in P.observe_skip("reoption.ipv6-route",
                                                             "hostname edge1\n")
        assert P.observe_skip("reoption.ipv6-route", "ipv6 unicast-routing\n") == ""

    def test_a_refused_line_is_kept_with_the_devices_answer(self):
        dev = _Device("hostname edge1\n", deaf={"router bgp 64999"})
        got, damaged = P.observe(["print.router-bgp"], dev.read(), dev.read, dev.send)
        (row,) = got["print.router-bgp"]["steps"]
        assert "Invalid input" in row["error"] and row["appeared"] == [] and damaged is None

    def test_it_stops_at_a_device_that_did_not_come_back(self):
        stuck = "no ntp server 192.0.2.11 prefer"
        dev = _Device("hostname edge1\n", deaf={stuck})
        got, damaged = P.observe([self.NTP, self.ROUTE], dev.read(), dev.read, dev.send)
        assert damaged["shape"] == self.NTP
        assert damaged["only_now"] and self.ROUTE not in got

    def test_the_scratch_is_documentation_addresses_and_no_account_or_access_line(self):
        assert len(P.OBSERVATIONS) >= 5
        for name, ob in P.OBSERVATIONS.items():
            text = " ".join(ln for step in ob["steps"] for ln in step)
            assert "username" not in text and "line vty" not in text, name
            assert "192.0.2." in text or "2001:DB8:" in text or name.startswith(
                ("print.", "show.")), name

    def test_a_show_command_is_asked_while_its_scratch_stands(self):
        """C2544 and C2761: the answer is kept beside the step it followed, and the loopback is
        gone after."""
        dev, asked = _Device("hostname edge1\n"), []
        before = dev.read()

        def show(command):
            asked.append((command, " ipv6 traffic-filter NMASPROBE6 in" in dev.read()))
            return "Loopback199 is up"
        got, damaged = P.observe(["show.ipv6-access-list"], before, dev.read, dev.send,
                                 show=show)
        steps = got["show.ipv6-access-list"]["steps"]
        assert "read" not in steps[0], "asked only where the observation names a command"
        assert steps[2]["read"] == {"command": "show ipv6 interface Loopback199",
                                    "output": "Loopback199 is up"}
        assert [bound for _c, bound in asked] == [False, True], "without the list, then with it"
        assert damaged is None and dev.read() == before

    def test_each_command_it_asks_is_read_only(self):
        from modules import readonly_commands
        commands = [c for ob in P.OBSERVATIONS.values() for c in (ob.get("reads") or {}).values()]
        assert len(commands) >= 3
        for command in commands:
            assert readonly_commands.refusal(command) == "", command

    def test_the_dry_run_connects_to_nothing_and_prints_each_step(self):
        out = subprocess.run([sys.executable, SCRIPT, "--observe", self.NTP],
                             capture_output=True, text=True, timeout=60, cwd=ROOT)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "DRY RUN" in out.stdout.upper()
        assert out.stdout.count("send:     ntp server 192.0.2.11 prefer") == 2, out.stdout
        assert "global.ip-route" not in out.stdout, "an observation alone probes no shape"

    def test_what_appears_is_kept_in_the_order_the_device_prints_it(self):
        """C2572: how a pool prints is its lines' order, too."""
        printed = ("ip dhcp pool NMASPROBE", " network 192.0.2.0 255.255.255.0",
                   " dns-server 192.0.2.53", " default-router 192.0.2.1")
        before = "hostname edge1\n"
        row = P.step_row(["ip dhcp pool NMASPROBE"], before, before + "\n".join(printed) + "\n")
        assert [p.split(" > ")[-1].strip() for p in row["appeared"]] == [
            p.strip() for p in printed]
        assert row["appeared"][1].startswith("ip dhcp pool NMASPROBE > "), "with its section"

    def test_an_unknown_observation_is_refused(self):
        out = subprocess.run([sys.executable, SCRIPT, "--observe", "reoption.nothing"],
                             capture_output=True, text=True, timeout=60, cwd=ROOT)
        assert out.returncode == 1 and "reoption.nothing" in out.stdout


class TestItsOwnLinesAreMercurys:
    """C4520: the probe's scratch lines on r2 (2026-12-12 03:25 and 06:42 UTC) read as "changed
    outside Mercury, 10 times": it held the device but left no record once the hold ended, so
    the attribution rule read its configuration lines as someone else's. Its run is now a run
    in Mercury's operations' record, with ``config_change``, from before its first send to the
    end of its hold (`heal.attribution`'s rule 4)."""

    NET, DEV, T0 = "Default", "edge1", 1_765_500_000.0

    @pytest.fixture(autouse=True)
    def _own_list(self, tmp_path, monkeypatch):
        """The network's data folder is the test's own (tests/test_saved_plans.py's `store`):
        the probe writes its run where attribution reads it."""
        folder = tmp_path / "lists" / "default"
        folder.mkdir(parents=True)
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(folder))
        monkeypatch.setattr("modules.config.list_data_path", lambda name: str(folder))

    def _attribute(self, at):
        from modules.heal import attribution as AT

        return AT.attribute(self.NET, self.DEV, at, holder=lambda n, d: None,
                            receipts=lambda n, d: [], rotations=lambda n: {})

    def _ran(self, damaged=None):
        """The run as main opens it (`privileged.probe_run` with the probe's own key, reason
        and `judged`), started at T0 and ended at T0 + 300."""
        from modules.nsot import privileged

        ticks = iter([self.T0, self.T0 + 300])
        with privileged.probe_run(self.NET, self.DEV, P.RUN_KEY,
                                  "removal probe: interface.ip-access-group", "agent (a test)",
                                  P.RUN_REASON, lambda: P.judged(damaged),
                                  clock=lambda: next(ticks)) as rec:
            during = privileged.get(self.NET, rec["id"])
            assert during["config_change"] and during["state"] == "running", during
        return privileged.get(self.NET, rec["id"])

    def test_a_line_during_the_run_is_mercurys(self):
        run = self._ran()
        got = self._attribute(self.T0 + 120)
        assert got["by"] == "mercury", got
        assert got["evidence"]["operation"]["id"] == run["id"]
        assert "removal probe: interface.ip-access-group" in got["words"]
        assert (run["state"], run["outcome"]) == ("done", "measured")

    def test_a_line_before_it_is_not(self):
        """The control: the span is the run's, not any time near it."""
        self._ran()
        assert self._attribute(self.T0 - 600)["by"] != "mercury"

    def test_a_run_that_did_not_restore_still_ends_and_says_so(self):
        run = self._ran(damaged={"shape": "interface.ip-access-group"})
        assert (run["state"], run["outcome"]) == ("failed", "not_restored")
        assert "interface.ip-access-group" in run["why"]
        assert self._attribute(self.T0 + 120)["by"] == "mercury"

    def test_main_records_the_run_inside_the_hold_before_it_connects_and_ends_it_there(self):
        """Parsed, not matched as text: the ``with`` that holds the device enters
        `privileged.probe_run` after the hold (so the run starts inside it, and ends before
        it is released), judged by the probe's own `judged`, and the session it connects and
        sends on is opened in that ``with``'s body."""
        import ast

        tree = ast.parse(open(SCRIPT, encoding="utf-8").read())
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        (hold,) = [n for n in ast.walk(main) if isinstance(n, ast.With) and any(
            "device_ops.hold" in ast.unparse(i.context_expr) for i in n.items)]
        items = [ast.unparse(i.context_expr) for i in hold.items]
        assert len(items) == 2 and items[0].startswith("device_ops.hold(") \
            and items[1].startswith("privileged.probe_run("), items
        assert "judged(damaged)" in items[1] and "RUN_KEY" in items[1], items[1]
        (tr,) = [s for s in hold.body if isinstance(s, ast.Try)]
        assert "open_ssh(" in ast.unparse(tr.body[0]), "it connects inside the hold's body"


class TestTheHeaderSeparatesTwoBehaviours:
    def test_numbered_and_named_lists_are_different_shapes(self):
        assert RM.shape_for(["ip access-list standard 97"], " 10 permit 192.0.2.1",
                            "leaf").key == "numbered-acl.list-entry"
        assert RM.shape_for(["ip access-list standard NAT-PRIVATE"],
                            " 10 permit 10.0.0.0 0.255.255.255", "leaf").key == "named-acl.entry"
        assert RM.shape_for(["ip access-list extended NMASPROBE"],
                            " 10 permit ip host 192.0.2.1 any", "leaf").key == "named-acl.entry"


class TestNotRestoredNamesVlanDat:
    """C4485: a VLAN shape's change is written to vlan.dat at once under VTP transparent, so
    NOT RESTORED never says a reload returns it; any other shape's text is as before."""

    def test_a_vlan_shape_says_a_reload_does_not_return_it(self):
        for shape in ("global.vlan", "global.vlan-unnamed"):
            words = P.not_restored_words("edge1", shape)
            assert words.startswith(f"NOT RESTORED: edge1 differs"), words
            assert "vlan.dat" in words and "a reload does NOT return it" in words, words
            assert "so a reload returns it" not in words, words

    def test_another_shape_still_says_a_reload_returns_it(self):
        words = P.not_restored_words("edge1", "interface.load-interval")
        assert "so a reload returns it" in words and "vlan.dat" not in words, words
        assert set(P.OBSERVATIONS) | set(P.EXEMPLARS) >= {"global.vlan", "global.vlan-unnamed"}
