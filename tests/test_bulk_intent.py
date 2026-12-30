"""NSOT_PLAN P.1b: one structured change to N devices' intent, ONE commit.

Real fleet intent (the parsers over the fleet fixtures, in the OLD logging
shape the committed intent has), a real config repo, and the P.1 move as the
change. The render is the real template render with a stub secret lookup.
"""

import copy
import os

import pytest

from modules.nsot import bulk_intent as BI
from modules.nsot import roundtrip
from modules.nsot.parsers import get_parser

FLEET = os.path.join(os.path.dirname(__file__), "fixtures", "configs", "fleet")
OLD_SETTINGS = ["trap critical", "origin-id hostname",
                "source-interface Loopback0"]
BLOCK = {"trap": "notifications", "origin_id": "hostname",
         "source_interface": "Loopback0", "hosts": ["10.255.1.10"],
         "heartbeat": 300}
P1_MOVE = [
    {"path": ["logging", "settings"], "before": OLD_SETTINGS, "after": []},
    {"path": ["logging", "hosts"], "before": ["10.255.1.10"], "after": []},
    {"path": ["logging", "syslog"], "before": BI.ABSENT, "after": BLOCK},
]


def _platform(name):
    return "cisco_iosxe" if name.startswith("r") else "cisco_ios"


def _old_shape_intent(name):
    """What the committed intent looks like today: parsed, then the syslog
    block folded back into settings/hosts (the pre-P.1 shape)."""
    with open(os.path.join(FLEET, f"{name}.cfg"), encoding="utf-8") as fh:
        hv = get_parser(_platform(name)).parse(fh.read())
    hv["logging"].pop("syslog", None)
    hv["logging"]["settings"] = list(OLD_SETTINGS)
    hv["logging"]["hosts"] = ["10.255.1.10"]
    hv.pop("secrets", None)
    return hv


def _render(host, hv):
    text = roundtrip.render(hv, _platform(host), secret_lookup=lambda r: "x")
    return text, True, []


@pytest.fixture
def lab(tmp_path, monkeypatch):
    from modules.nsot import hostvars, repo as R
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: {
                            "nsot_git_author_name": "NMAS",
                            "nsot_git_author_email": "nmas@localhost",
                            "nsot_device_tag_retention": 50,
                        }.get(key, default))
    list_dir = tmp_path / "lab"
    list_dir.mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir",
                        lambda name: str(list_dir))
    # The path named without creating it, the same folder (the product derives the one from
    # the other; C3519's measured read uses it).
    monkeypatch.setattr("modules.config.list_data_path", lambda name: str(list_dir))
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda c: None)
    repo = str(list_dir / "config_repo")
    R.init_repo(repo)
    for name in ("s1", "s2", "r1", "r3"):
        hostvars.write_committed(repo, _old_shape_intent(name))
    R.save_host_vars("Lab", ["s1", "s2", "r1", "r3"], message="host_vars: seed", source="test")
    return repo, hostvars, R


def _plan(repo, devices, steps=P1_MOVE, render=_render):
    return BI.plan(repo, devices, steps, render=render, summary="syslog block")


class TestTheHeadlineIsTheClaim:
    def test_the_p1_move_is_one_group_across_both_platforms(self, lab):
        repo, _hv, _R = lab
        r = _plan(repo, ["s1", "s2", "r1", "r3"])
        assert r["ok"] and r["refused"] == []
        assert r["headline"] == "4 device(s), 1 group(s)"
        g = r["groups"][0]
        assert "logging trap notifications" in g["added"]
        assert "logging trap critical" in g["removed"]
        assert "event manager applet NMAS-HEARTBEAT" in g["added"]

    def test_a_divergent_render_is_a_second_group_in_the_headline(self, lab):
        """Same change, one device renders it differently: 2 groups, and the
        headline says so rather than a detail below it."""
        repo, _hv, _R = lab

        def odd(host, hv):
            text, d, r = _render(host, hv)
            if host == "r3" and (hv["logging"].get("syslog")):
                text += "\nlogging buffered 8192\n"
            return text, d, r
        r = _plan(repo, ["s1", "s2", "r1", "r3"], render=odd)
        assert r["headline"] == "4 device(s), 2 group(s)"
        assert [g["devices"] for g in r["groups"]] == [["r1", "s1", "s2"], ["r3"]]


class TestRefusals:
    def test_a_drifted_before_state_is_refused_with_both_operands(self, lab):
        repo, hostvars, R = lab
        doc = hostvars.read_committed(repo, "s2")
        doc["logging"]["settings"] = ["trap errors", "origin-id hostname",
                                      "source-interface Loopback0"]
        hostvars.write_committed(repo, doc)
        R.save_host_vars("Lab", ["s2"], message="host_vars: s2 drift", source="test")
        r = _plan(repo, ["s1", "s2", "r1"])
        assert [x["device"] for x in r["refused"]] == ["s2"]
        mm = r["refused"][0]["mismatched"][0]
        assert mm["path"] == "logging.settings"
        assert mm["expected"] == OLD_SETTINGS and mm["has"][0] == "trap errors"
        assert r["headline"] == "2 device(s), 1 group(s), 1 refused"

    def test_c4482_a_new_access_list_with_no_type_is_refused_naming_the_whole_form(self, lab):
        """C4482: an access list made by a field step carries no type, by which it is keyed
        and rendered; refused at the gate, naming the whole form, never given a guessed type.
        The whole form with its type is not refused so."""
        repo, _hostvars, _R = lab
        entries = ["permit ipv6 2001:db8:10::/64 host 2001:db8::8",
                   "permit ip 192.0.2.0 0.0.0.255 host 198.51.100.8"]
        steps = [{"path": ["acls", "WEB-OUT", "entries"], "before": BI.ABSENT,
                  "after": entries}]
        r = _plan(repo, ["r1"], steps=steps)
        assert [x["device"] for x in r["refused"]] == ["r1"], r
        assert ("access list WEB-OUT names no type: set acls.WEB-OUT whole, with its type and "
                "entries ({type, entries}), to add it") in r["refused"][0]["reason"]
        whole = [{"path": ["acls", "WEB-OUT"], "before": BI.ABSENT,
                  "after": {"type": "extended", "entries": entries[1:]}}]
        r = _plan(repo, ["r1"], steps=whole)
        assert not any("names no type" in x["reason"] for x in r["refused"]), r
        assert BI.untyped_new_acls({"acls": [{"name": "OLD"}]}, {"acls": [{"name": "OLD"}]}) \
            == [], "an access list intent already held is not judged here"

    def test_an_empty_logging_block_like_r6s_is_refused(self, lab):
        repo, hostvars, R = lab
        doc = hostvars.read_committed(repo, "r3")
        doc["logging"] = {"hosts": [], "settings": []}
        hostvars.write_committed(repo, doc)
        R.save_host_vars("Lab", ["r3"], message="host_vars: r3 like r6", source="test")
        r = _plan(repo, ["r1", "r3"])
        assert [x["device"] for x in r["refused"]] == ["r3"]

    def test_a_key_the_change_does_not_name_is_irrelevant(self, lab):
        """`console` exists on the switches and not on the routers; the
        change does not mention it, so it neither refuses nor moves."""
        repo, hostvars, R = lab
        # Floors: the case exists in the fixtures, in both directions.
        assert "console" in hostvars.read_committed(repo, "s1")["logging"]
        assert "console" not in hostvars.read_committed(repo, "r1")["logging"]
        r = _plan(repo, ["s1", "r1"])
        assert not r["refused"] and len(r["accepted"]) == 2
        assert BI.apply("Lab", repo, ["s1", "r1"], P1_MOVE, r["hash"],
                        render=_render, summary="x", actor="t")["ok"]
        assert "console" in hostvars.read_committed(repo, "s1")["logging"]
        assert "console" not in hostvars.read_committed(repo, "r1")["logging"]

    def test_an_unknown_path_refuses_the_whole_change(self, lab):
        repo, _hv, _R = lab
        r = _plan(repo, ["s1"], steps=[{"path": ["loging", "settings"],
                                        "before": [], "after": []}])
        assert r["ok"] is False and "loging.settings" in r["error"]
        assert r["accepted"] == [] and r["refused"] == []

    def test_a_hand_formatted_file_is_refused_not_reformatted(self, lab):
        repo, hostvars, _R = lab
        path = hostvars.committed_path(repo, "s1")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write("# a note somebody left\n")
        # COMMITTED: the before-state is HEAD (C104), and an uncommitted
        # append is ignored (tests/test_readers_use_what_is_committed.py).
        assert _R.save_host_vars("Lab", ["s1"], message="host_vars: s1 note", source="test")["ok"]
        r = _plan(repo, ["s1", "s2"])
        assert [x["device"] for x in r["refused"]] == ["s1"]
        assert "hand-formatted" in r["refused"][0]["reason"]
        assert r["refused"][0]["mismatched"] == [], "its before-state matched"

    def test_every_reason_is_reported_not_the_first(self, lab):
        """Measured on the live repo: r6 was refused as hand-formatted and
        its empty logging went unreported."""
        repo, hostvars, R = lab
        doc = hostvars.read_committed(repo, "r3")
        doc["logging"] = {"hosts": [], "settings": []}
        hostvars.write_committed(repo, doc)
        with open(hostvars.committed_path(repo, "r3"), "a") as fh:
            fh.write("# hand-written\n")
        R.save_host_vars("Lab", ["r3"], message="host_vars: r3 like r6", source="test")
        refused = _plan(repo, ["r3"])["refused"][0]
        assert "hand-formatted" in refused["reason"]
        assert "not what the change expects" in refused["reason"]
        assert {m["path"] for m in refused["mismatched"]} == {
            "logging.settings", "logging.hosts"}

    def test_a_result_the_gate_refuses_is_refused(self, lab):
        repo, _hv, _R = lab
        partial = copy.deepcopy(P1_MOVE)
        partial[2]["after"] = {**BLOCK, "heartbeat": 0}
        r = _plan(repo, ["s1"], steps=partial)
        assert r["refused"] and "heartbeat" in r["refused"][0]["reason"]

    def test_a_contradiction_the_change_makes_is_refused_by_name(self, lab):
        """C1429: a bulk "enable" on an interface intent holds shut would leave both keys; the
        result is refused naming the interface and both keys, as a hand edit is."""
        repo, hostvars, _R = lab
        doc = hostvars.read_committed(repo, "s1")
        iface = next(i for i in doc["interfaces"]
                     if not i.get("shutdown") and not i.get("no_shutdown"))
        steps = [{"path": ["interfaces", iface["name"], "shutdown"],
                  "before": iface.get("shutdown", BI.ABSENT), "after": True},
                 {"path": ["interfaces", iface["name"], "no_shutdown"],
                  "before": iface.get("no_shutdown", BI.ABSENT), "after": True}]
        r = _plan(repo, ["s1"], steps=steps)
        assert r["refused"], r
        assert (f"{iface['name']} sets both 'shutdown' and 'no_shutdown'"
                in r["refused"][0]["reason"])
        one = _plan(repo, ["s1"], steps=steps[1:])
        assert not one["refused"], one["refused"]

    def test_eligibility_refuses_by_name(self, lab):
        repo, _hv, _R = lab
        r = BI.plan(repo, ["s1", "gone"], P1_MOVE, render=_render,
                    eligible=lambda h: "not in inventory" if h == "gone" else "")
        assert [x["device"] for x in r["refused"]] == ["gone"]


class TestApplyIsOneShotAndOneCommit:
    def test_one_commit_names_the_devices_and_the_refused(self, lab):
        repo, hostvars, R = lab
        doc = hostvars.read_committed(repo, "r3")
        doc["logging"] = {"hosts": [], "settings": []}
        hostvars.write_committed(repo, doc)
        R.save_host_vars("Lab", ["r3"], message="host_vars: r3 like r6", source="test")
        before = R.git(repo, "rev-list", "--count", "HEAD")[1]
        preview = _plan(repo, ["s1", "s2", "r1", "r3"])
        out = BI.apply("Lab", repo, ["s1", "s2", "r1", "r3"], P1_MOVE,
                       preview["hash"], render=_render,
                       summary="syslog block (P.1)", actor="t@example.com")
        assert out["ok"], out
        assert int(R.git(repo, "rev-list", "--count", "HEAD")[1]) == int(before) + 1
        _rc, body, _e = R.git(repo, "log", "-1", "--format=%s%n%b")
        assert "3 device(s), 1 group(s)" in body
        assert "Devices: r1,s1,s2" in body and "Refused: r3" in body
        _rc, files, _e = R.git(repo, "show", "--name-only", "--format=", "HEAD")
        assert sorted(files.split()) == ["host_vars/r1.yml", "host_vars/s1.yml",
                                         "host_vars/s2.yml"]
        assert hostvars.read_committed(repo, "s1")["logging"]["syslog"] == BLOCK

    def test_a_file_that_moved_since_the_preview_refuses_everything(self, lab):
        repo, hostvars, R = lab
        preview = _plan(repo, ["s1", "s2"])
        doc = hostvars.read_committed(repo, "s2")
        doc["ntp_servers"] = ["192.0.2.1"]
        hostvars.write_committed(repo, doc)
        R.save_host_vars("Lab", ["s2"], message="host_vars: s2 ntp", source="test")
        out = BI.apply("Lab", repo, ["s1", "s2"], P1_MOVE, preview["hash"],
                       render=_render, summary="x", actor="t")
        assert out["ok"] is False and "that hash doesn't match the preview" in out["error"]
        assert "syslog" not in hostvars.read_committed(repo, "s1")["logging"] \
            or not hostvars.read_committed(repo, "s1")["logging"]["syslog"]

    def test_uncommitted_intent_would_ride_along_so_it_refuses(self, lab):
        repo, hostvars, _R = lab
        preview = _plan(repo, ["s1"])
        with open(hostvars.committed_path(repo, "r3"), "a") as fh:
            fh.write("mtu: 9000\n")
        out = BI.apply("Lab", repo, ["s1"], P1_MOVE, preview["hash"],
                       render=_render, summary="x", actor="t")
        assert out["ok"] is False and "uncommitted" in out["error"]

    def test_one_device_reverts_alone_from_the_shared_commit(self, lab):
        """The CLAUDE.md correction, pinned: revert reads and writes only the
        device's own file, so a shared commit does not couple devices."""
        repo, hostvars, R = lab
        preview = _plan(repo, ["s1", "s2"])
        assert BI.apply("Lab", repo, ["s1", "s2"], P1_MOVE, preview["hash"],
                        render=_render, summary="syslog block",
                        actor="t")["ok"]
        out = hostvars.plan_revert(repo, "s1")
        assert out["ok"], out
        # Revert intent's apply writes the plan's document, then commits (C2196;
        # `intent_ops.revert_apply`); intent is read from HEAD.
        hostvars.write_committed(repo, out["document"])
        assert R.save_host_vars("Lab", ["s1"], message="host_vars: s1 revert", source="test")["ok"]
        assert hostvars.read_committed(repo, "s1")["logging"]["settings"] == OLD_SETTINGS
        assert hostvars.read_committed(repo, "s2")["logging"]["syslog"] == BLOCK


class TestTheEntryPoints:
    """Through `routes.templatize.bulk_plan_of`, THE preview v2's Change a setting calls (the
    JSON route these drove before left at 7.8 on 2026-10-15)."""

    def test_the_list_is_carried_never_inferred(self):
        from routes.templatize import bulk_plan_of
        report, status = bulk_plan_of({"devices": ["s1"], "steps": P1_MOVE})
        assert status == 400 and "list_name is required" in report["error"]

    def test_an_unknown_list_is_refused_and_not_created(self, tmp_path,
                                                        monkeypatch):
        from routes.templatize import bulk_plan_of
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        report, status = bulk_plan_of({"list_name": "Nope", "devices": ["s1"],
                                       "steps": P1_MOVE})
        assert status == 400 and "no device list named" in report["error"]
        # The registry seeds its own `default` list on first read (pre-
        # existing behaviour); what must not exist is the MISTYPED one.
        assert not any(n.lower() == "nope" for n in os.listdir(tmp_path))

    def test_the_shipped_p1_change_file_is_the_tested_change(self):
        """The file an operator runs is the change these tests prove."""
        import json
        with open("lab/intent-changes/p1-syslog-block.json") as fh:
            shipped = json.load(fh)["steps"]
        assert [{"path": s["path"], "before": s["before"], "after": s["after"]}
                for s in shipped] == P1_MOVE


class TestAFailedCommitLeavesNothingWritten:
    """C106: when the commit failed, the written host_vars stayed on disk,
    uncommitted, and the CLI printed "REFUSED", which reads as nothing having
    happened. They are put back as committed, and the message says so."""

    def test_the_files_are_put_back_and_the_message_says_nothing_changed(self, lab):
        import subprocess

        repo, hostvars, R = lab
        before = {d: hostvars.committed_at_head(repo, d)[0] for d in ("s1", "s2")}
        hook = os.path.join(repo, ".git", "hooks", "pre-commit")
        with open(hook, "w") as fh:
            fh.write("#!/bin/sh\necho refused-by-hook >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        preview = _plan(repo, ["s1", "s2"])
        out = BI.apply("Lab", repo, ["s1", "s2"], P1_MOVE, preview["hash"],
                       render=_render, summary="syslog block", actor="t")
        assert out["ok"] is False and out["left_uncommitted"] == []
        assert "put back as committed: nothing changed" in out["error"]
        assert "refused-by-hook" in out["error"]
        for d, text in before.items():
            with open(hostvars.committed_path(repo, d), encoding="utf-8") as fh:
                assert fh.read() == text, f"{d} was left as written"
        status = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--", "host_vars"],
                                capture_output=True, text=True).stdout
        assert status == "", status


class TestThePreviewShowsWhatEachStanzaGains:
    """The operator, 2026-10-01: the vty standardisation's preview showed
    only headings, because each setting line already existed under another
    stanza, and a mistyped --apply hash read "the intent changed"."""

    R1 = open("tests/fixtures/configs/fleet/r1.cfg", encoding="utf-8").read()
    ONE = "line vty 0 4\n logging synchronous\n login local\n length 0\n transport input all\n"

    def _after(self):
        import re
        return re.sub(r"(?ms)^line vty 0\n.*?^line vty 2 4\n(?: [^\n]*\n)*", self.ONE, self.R1)

    def test_the_regrouped_vty_lines_are_shown_under_each_header(self):
        from modules.nsot.bulk_intent import _render_delta
        d = _render_delta(self.R1, self._after())
        assert d["added"] == ["line vty 0 4", " logging synchronous", " login local",
                              " length 0", " transport input all"]
        assert d["removed"][:5] == ["line vty 0", " logging synchronous", " login local",
                                    " transport input all", "line vty 1"]
        assert "line vty 2 4" in d["removed"]

    def test_a_changed_line_inside_a_kept_stanza_is_drawn_under_it(self):
        from modules.nsot.bulk_intent import _render_delta
        before = "router ospf 1\n passive-interface default\n network 192.0.2.0 0.0.0.255 area 0\n"
        after = before.replace("area 0", "area 1")
        assert _render_delta(before, after) == {
            "added": ["router ospf 1", " network 192.0.2.0 0.0.0.255 area 1"],
            "removed": ["router ospf 1", " network 192.0.2.0 0.0.0.255 area 0"]}


class TestAListItemByWhatIdentifiesIt:
    """2026-12-01, the assistant's drain plan: a list item was found only by its `name`, so a
    routing process (keyed by `process`) could never be read or set, and every plan editing
    one was refused as "intent holds nothing". Each item by its name, process or id; an
    ambiguous step finds nothing, never the first of two."""

    DOC = {"routing": {"ospf": [{"process": "1", "settings": ["router-id 192.0.2.1"]}],
                       "ospfv3": [{"process": "1", "raw": ["router-id 192.0.2.1"]}]},
           "vlans": [{"id": 100, "name": "CORE"}, {"id": 200, "name": "EDGE"}],
           "interfaces": [{"name": "GigabitEthernet2", "ipv6": ["2001:db8::1/64"]}],
           "twice": [{"process": "1", "x": 1}, {"name": "1", "x": 2}]}

    def test_a_process_by_its_number_reads_and_sets(self):
        doc = copy.deepcopy(self.DOC)
        assert BI.get_path(doc, ["routing", "ospf", "1", "settings"]) == ["router-id 192.0.2.1"]
        assert BI.get_path(doc, ["routing", "ospfv3", "1", "raw"]) == ["router-id 192.0.2.1"]
        assert BI.set_path(doc, ["routing", "ospfv3", "1", "raw"],
                           ["router-id 192.0.2.1", "max-metric router-lsa"])
        assert doc["routing"]["ospfv3"][0]["raw"][-1] == "max-metric router-lsa"

    def test_an_address_family_by_its_afi_or_family_reads_and_sets_ipv4_and_ipv6(self):
        """C4423 (the operator's screenshot, 2026-12-01): a plan adding r3's IPv6 BGP network
        at routing.bgp.address_families.ipv6.networks was refused as "intent holds nothing
        (absent)": BGP's address families are keyed by `afi` (r3's committed intent, read
        masked on the host), OSPFv3's by `family`."""
        doc = {"routing": {
            "bgp": {"asn": 65001, "address_families": [
                {"afi": "ipv4", "networks": ["network 192.0.2.0 mask 255.255.255.0"]},
                {"afi": "ipv6", "networks": []}]},
            "ospfv3": [{"process": "1", "address_families": [{"family": "ipv6",
                                                              "raw": ["default-information"]}]}]}}
        bgp = ["routing", "bgp", "address_families"]
        assert BI.get_path(doc, bgp + ["ipv4", "networks"]) == [
            "network 192.0.2.0 mask 255.255.255.0"]
        assert BI.get_path(doc, bgp + ["ipv6", "networks"]) == []
        assert BI.set_path(doc, bgp + ["ipv6", "networks"], ["network 2001:DB8::/32"])
        assert doc["routing"]["bgp"]["address_families"][1]["networks"] == [
            "network 2001:DB8::/32"]
        assert BI.get_path(doc, ["routing", "ospfv3", "1", "address_families", "ipv6",
                                 "raw"]) == ["default-information"]

    def test_a_new_acl_vlan_or_user_is_added_and_an_interface_never_invented(self):
        """C4428 (the operator's paste, 2026-12-01: "Whats the point of having this if it just
        refuses everything?? Make it work"): a plan adding the access list `acls.PBR-WEB-OUT`
        was refused as "holds no item of that name". A new named item of any list but
        interfaces is added, whole or by a field of it; an interface is still never invented;
        an ambiguous name still sets nothing."""
        doc = copy.deepcopy(self.DOC)
        acl = {"type": "extended", "entries": ["permit ip 10.10.10.0 0.0.0.255 host 8.8.8.8"]}
        assert BI.set_path(doc, ["acls", "PBR-WEB-OUT"], acl)
        assert doc["acls"] == [dict(acl, name="PBR-WEB-OUT")]
        v6 = ["permit ipv6 2001:db8:10::/64 host 2001:4860:4860::8888"]
        assert BI.set_path(doc, ["acls", "PBR-WEB6-OUT", "entries"], v6)
        assert BI.get_path(doc, ["acls", "PBR-WEB6-OUT", "entries"]) == v6
        assert BI.set_path(doc, ["vlans", "300", "name"], "WEB")
        # A VLAN as the parser writes one: its id text, its other lines a list (C4450).
        assert BI.get_path(doc, ["vlans", "300"]) == {"id": "300", "name": "WEB", "extra": []}
        assert BI.set_path(doc, ["acls", "PBR-WEB-OUT"], {"__absent__": True})
        assert [a["name"] for a in doc["acls"]] == ["PBR-WEB6-OUT"]
        # Never invented; never one of two.
        assert not BI.set_path(doc, ["interfaces", "GigabitEthernet9", "description"], "x")
        assert not BI.set_path(doc, ["interfaces", "GigabitEthernet9"], {"shutdown": True})
        assert [i["name"] for i in doc["interfaces"]] == ["GigabitEthernet2"]
        assert not BI.set_path(doc, ["twice", "1", "x"], 3)

    def test_a_name_or_an_id_still_finds_its_item_ipv4_and_ipv6(self):
        doc = copy.deepcopy(self.DOC)
        assert BI.get_path(doc, ["vlans", "200", "name"]) == "EDGE"
        assert BI.get_path(doc, ["vlans", "CORE", "id"]) == 100
        assert BI.get_path(doc, ["interfaces", "GigabitEthernet2", "ipv6"]) == ["2001:db8::1/64"]

    @pytest.mark.parametrize("address", ["192.0.2.1", "2001:db8::1"])
    def test_c4424_a_bgp_neighbour_by_its_address_through_a_dotted_path(self, address):
        """C4424: BGP neighbours are keyed by `address`, and an IPv4 address's dots split a
        dotted path, so `routing.bgp.neighbors.192.0.2.1.remote_as` named no item. The path's
        one splitter (`split_path`, the assistant's plans' among them) keeps the address one
        step, and the neighbour is found by it, IPv4 and IPv6."""
        from modules import plan_engine
        doc = {"routing": {"bgp": {"asn": 65001, "neighbors": [
            {"address": address, "remote_as": 65002},
            {"address": "192.0.2.9", "remote_as": 65003}]}}}
        text = f"routing.bgp.neighbors.{address}.remote_as"
        path = BI.split_path(text)
        assert path == ["routing", "bgp", "neighbors", address, "remote_as"], path
        (change,), why = plan_engine.changes_of(
            [{"path": text, "before": 65002, "after": 65010}])
        assert why == "" and change["path"] == path, (change, why)
        assert BI.get_path(doc, path) == 65002
        assert BI.set_path(doc, path, 65010)
        assert [n["remote_as"] for n in doc["routing"]["bgp"]["neighbors"]] == [65010, 65003]
        assert BI.split_path("routing.ospf.1.areas.0") == ["routing", "ospf", "1", "areas", "0"]
        assert BI.split_path("a.198.51.100.0/24.b") == ["a", "198.51.100.0/24", "b"]

    def test_a_step_two_items_answer_finds_nothing_and_sets_nothing(self):
        doc = copy.deepcopy(self.DOC)
        assert BI._is_absent(BI.get_path(doc, ["twice", "1", "x"]))
        assert not BI.set_path(doc, ["twice", "1", "x"], 3)
        assert doc["twice"] == self.DOC["twice"]
        assert BI._is_absent(BI.get_path(doc, ["routing", "ospf", "2", "settings"]))



def _parsed(name):
    with open(os.path.join(FLEET, f"{name}.cfg"), encoding="utf-8") as fh:
        hv = get_parser(_platform(name)).parse(fh.read())
    hv.pop("secrets", None)
    return hv


def _rendered(name, hv):
    return roundtrip.render(hv, _platform(name), secret_lookup=lambda r: "x")


class TestANewItemIsShapedAsTheParserWritesOne:
    """C4450 (the independent review of 2026-12-02): every new list item a plan added was made
    `{name: key}`, so a new IP SLA rendered `ip sla` with no id (the editor's check refused it,
    while the assistant's words offer IP SLA), a new address family had no `afi` or `family`,
    and a new VLAN's id was a number where the parser's is text. Each new item is identified
    as the parser writes one, read here against the parser's items of captured configs."""

    #: Each numbered list (keyed by `id` in `intent_layers.KEY_FIELDS`, or a routing process),
    #: the steps naming it, and a capture whose parser output holds items of it. OSPFv3: no
    #: capture holds a process.
    CAPTURED = {"vlans": (["vlans"], "s1"), "tracks": (["tracks"], "s1"),
                "ip_sla": (["ip_sla"], "r1"), "ospf": (["routing", "ospf"], "r1")}
    UNCAPTURED = {"ospfv3"}

    def test_every_numbered_list_is_read_against_a_capture_or_named_uncaptured(self):
        from modules.nsot.intent_layers import KEY_FIELDS
        numbered = {k for k, v in KEY_FIELDS.items() if v == ("id",)}
        assert set(self.CAPTURED) | self.UNCAPTURED == numbered | set(BI.ROUTING_PROCESSES)

    @pytest.mark.parametrize("list_key", sorted(CAPTURED))
    def test_a_numbered_list_s_new_item_is_its_parsed_item_s_field_and_type(self, list_key):
        steps, host = self.CAPTURED[list_key]
        items = BI.get_path(_parsed(host), steps)
        field, kind = BI._key_of(steps)
        assert field in ("id", "process")
        assert items, f"{host} holds no {list_key}: the capture reaches no case"
        assert all(type(i[field]) is kind for i in items), (list_key, items)
        new = BI._new_item(steps, "7")
        assert new[field] == kind("7") and type(new[field]) is kind
        # Only a number, in ASCII digits, as the device prints it.
        assert BI._new_item(steps, "PROBE") is None
        assert BI._new_item(steps, "²") is None
        assert BI._new_item(steps, "010")[field] == kind("10")

    def test_a_new_item_carries_the_parser_s_own_defaults(self):
        """The parser's defaults for a list's items (`BaseParser.ITEM_DEFAULTS`), one table:
        every parsed item carries them, and a new item does."""
        from modules.nsot.parsers.base import BaseParser
        hv = {"vlans": _parsed("s1")["vlans"], "users": _parsed("s1")["users"]}
        for list_key, fields in BaseParser.ITEM_DEFAULTS.items():
            assert hv[list_key], f"s1 holds no {list_key}: the capture reaches no case"
            assert all(set(fields) <= set(i) for i in hv[list_key]), list_key
            new = BI._new_item([list_key], "7")
            assert {k: new[k] for k in fields} == fields, list_key

    @pytest.mark.parametrize("steps,host,field", [
        (["routing", "bgp", "address_families"], "r3", "afi"),
        (["vrfs", "clab-mgmt", "address_families"], "r1", "family")])
    def test_an_address_family_is_keyed_as_its_owner_s_parsed_families(self, steps, host, field):
        items = BI.get_path(_parsed(host), steps)
        assert [i[field] for i in items] == ["ipv4", "ipv6"]
        assert BI._new_item(steps, "ipv6")[field] == "ipv6"

    #: Each `NEW_ITEM_FIELDS` entry, the steps of a captured list of it, and the capture.
    FIELDS_CAPTURED = {"ip_sla": (["ip_sla"], "r1"), "vrfs": (["vrfs"], "r1"),
                       ("bgp", "address_families"): (["routing", "bgp", "address_families"],
                                                     "r3"),
                       ("vrfs", "address_families"): (["vrfs", "clab-mgmt",
                                                       "address_families"], "r1")}

    def test_every_new_item_field_entry_is_read_against_a_capture(self):
        assert set(self.FIELDS_CAPTURED) == set(BI.NEW_ITEM_FIELDS)

    @pytest.mark.parametrize("shape", sorted(FIELDS_CAPTURED, key=str))
    def test_a_new_item_carries_each_field_every_parsed_item_carries(self, shape):
        """The fields are the parser's for an empty block: every parsed item carries each,
        a list where the parser's is a list, the same line where it is a line."""
        steps, host = self.FIELDS_CAPTURED[shape]
        items = BI.get_path(_parsed(host), steps)
        new = BI._new_item(steps, {"ip_sla": "7", "vrfs": "BLUE"}.get(shape, "ipv6"))
        assert items
        for key, empty in BI.NEW_ITEM_FIELDS[shape].items():
            for item in items:
                assert type(item[key]) is type(empty), (shape, key, item)
                if isinstance(empty, str):
                    assert item[key] == empty, (shape, key, item)
            assert new[key] == empty

    def test_a_new_ip_sla_renders_with_its_id_ipv4_and_ipv6(self):
        hv = _parsed("r1")
        assert BI.set_path(hv, ["ip_sla", "98"], {"settings": [" icmp-echo 192.0.2.1"]})
        assert BI.set_path(hv, ["ip_sla", "99", "settings"], [" icmp-echo 2001:db8::1"])
        text = _rendered("r1", hv)
        assert "ip sla 98\n icmp-echo 192.0.2.1\n" in text
        assert "ip sla 99\n icmp-echo 2001:db8::1\n" in text

    def test_a_new_vlan_and_track_render_by_their_number(self):
        hv = _parsed("s1")
        assert BI.set_path(hv, ["vlans", "300", "name"], "WEB")
        assert BI.set_path(hv, ["tracks", "9"],
                           {"spec": "interface GigabitEthernet0/1 line-protocol"})
        assert BI.get_path(hv, ["vlans", "300"]) == {"id": "300", "name": "WEB", "extra": []}
        text = _rendered("s1", hv)
        assert "vlan 300\n name WEB\n" in text
        assert "track 9 interface GigabitEthernet0/1 line-protocol\n" in text

    def test_a_new_bgp_and_vrf_address_family_render_ipv6(self):
        r3 = _parsed("r3")
        afs = r3["routing"]["bgp"]["address_families"]
        afs[:] = [a for a in afs if a["afi"] != "ipv6"]
        assert BI.set_path(r3, ["routing", "bgp", "address_families", "ipv6", "networks"],
                           ["network 2001:DB8::/32"])
        assert " address-family ipv6\n" in _rendered("r3", r3)
        assert BI.get_path(r3, ["routing", "bgp", "address_families", "ipv6"])["afi"] == "ipv6"
        r1 = _parsed("r1")
        vrf = BI.get_path(r1, ["vrfs", "clab-mgmt"])
        vrf["address_families"] = [a for a in vrf["address_families"] if a["family"] != "ipv6"]
        # A field of the new family: its closing line is the parser's, not the plan's.
        assert BI.set_path(r1, ["vrfs", "clab-mgmt", "address_families", "ipv6", "settings"],
                           ["route-target export 65001:6"])
        assert (" address-family ipv6\n  route-target export 65001:6\n exit-address-family\n"
                in _rendered("r1", r1))

    def test_a_new_vrf_and_its_family_in_one_path_render_ipv6(self):
        """C4450's review: a new VRF had no `address_families` list, so its family was made a
        mapping and the render failed; a VRF named `bgp` took BGP's `afi`."""
        r1 = _parsed("r1")
        for name in ("BLUE", "bgp"):
            assert BI.set_path(r1, ["vrfs", name, "address_families", "ipv6", "settings"],
                               ["route-target export 65001:6"])
            assert BI.get_path(r1, ["vrfs", name, "address_families", "ipv6", "family"]) == "ipv6"
        text = _rendered("r1", r1)
        assert ("vrf definition BLUE\n address-family ipv6\n  route-target export 65001:6\n"
                " exit-address-family\n") in text
        assert "vrf definition bgp\n address-family ipv6\n" in text

    def test_a_new_user_renders_with_the_parser_s_defaults(self):
        s1 = _parsed("s1")
        assert BI.set_path(s1, ["users", "operator2"], {"privilege": 15})
        assert BI.get_path(s1, ["users", "operator2"])["secret_ref"] == ""
        assert "username operator2 privilege 15" in _rendered("s1", s1)

    def test_what_no_step_can_name_is_refused_and_nothing_is_added(self):
        hv = _parsed("r1")
        before = copy.deepcopy(hv)
        # A static route is its family and its spec: no step names one, new or held (C4450's
        # review, its HIGH: `static_routes.ipv6` replaced r1's one IPv6 route in intent while
        # a merge-only deploy kept the old one on the device).
        assert [r["family"] for r in hv["static_routes"]].count("ipv6") == 1
        assert not BI.set_path(hv, ["static_routes", "0.0.0.0", "spec"],
                               "0.0.0.0 0.0.0.0 192.0.2.1")
        assert not BI.set_path(hv, ["static_routes", "::"], {"spec": "::/0 2001:db8::1"})
        assert not BI.set_path(hv, ["static_routes", "ipv6"], {"spec": "::/0 2001:db8::1"})
        assert not BI.set_path(hv, ["static_routes", "ipv4"], BI.ABSENT)
        assert not BI.set_path(hv, ["static_routes", "ipv6", "spec"], "::/0 2001:db8::1")
        # A numbered list's new item by a name, or by a digit that is not ASCII.
        assert not BI.set_path(hv, ["ip_sla", "PROBE", "settings"], [" icmp-echo 192.0.2.1"])
        assert not BI.set_path(hv, ["tracks", "UPLINK"], {"spec": "ip route 0.0.0.0 0.0.0.0"})
        assert not BI.set_path(hv, ["tracks", "²", "spec"], "ip route 0.0.0.0 0.0.0.0")
        # A step naming one item whose change names another.
        assert not BI.set_path(hv, ["ip_sla", "1"], {"id": "2", "settings": []})
        assert not BI.set_path(hv, ["ip_sla", "300"], {"id": "301", "settings": []})
        # A number written with a leading zero is the item it names: no second IP SLA 1.
        assert not BI.set_path(hv, ["ip_sla", "01", "frequency"], 10)
        assert hv == before
        # A step into a list of lines names no item (C4450's re-review, its HIGH: it appended
        # a mapping the template printed as a line under `ip sla 1`), held or new, IPv4 and IPv6.
        assert not BI.set_path(hv, ["ip_sla", "1", "settings", "x"], {"a": "b"})
        assert not BI.set_path(hv, ["ip_sla", "1", "settings", "x", "y"], "icmp-echo 2001:db8::1")
        assert not BI.set_path(hv, ["vrfs", "clab-mgmt", "settings", "rd"], {"x": "192.0.2.1:1"})
        assert hv == before
        # Removing a field of no item changes nothing, and is no refusal.
        assert BI.set_path(hv, ["ip_sla", "300", "frequency"], BI.ABSENT)
        assert hv == before
        # A refused step leaves no list it made behind.
        empty = {}
        assert not BI.set_path(empty, ["tracks", "UPLINK", "spec"], "x")
        assert not BI.set_path(empty, ["static_routes", "ipv4", "spec"], "x")
        assert empty == {}
        # The whole list still sets.
        routes = [{"family": "ipv6", "spec": "::/0 2001:db8::1"}]
        assert BI.set_path(hv, ["static_routes"], routes)
        assert hv["static_routes"] == routes

    def test_an_item_s_identifying_field_is_stored_in_the_parser_s_type(self):
        """C4450's re-review: `vlans.300 = {id: 300}` passed the text comparison and stored
        the number."""
        hv = _parsed("s1")
        assert BI.set_path(hv, ["vlans", "300"], {"id": 300, "name": "WEB"})
        assert BI.set_path(hv, ["tracks", "9"], {"id": "9", "spec": "ip route 0.0.0.0 0.0.0.0"})
        assert BI.set_path(hv, ["vlans", "10"], {"id": 10, "name": "USERS"})
        assert BI.get_path(hv, ["vlans", "300", "id"]) == "300"
        assert BI.get_path(hv, ["tracks", "9", "id"]) == 9
        assert BI.get_path(hv, ["vlans", "10", "id"]) == "10"

    def test_an_item_set_whole_keeps_the_field_its_step_matched(self):
        hv = _parsed("s1")
        assert BI.set_path(hv, ["vlans", "10"], {"name": "USERS"})
        assert BI.get_path(hv, ["vlans", "10"]) == {"id": "10", "name": "USERS", "extra": []}
        assert "vlan 10\n name USERS\n" in _rendered("s1", hv)
        r1 = _parsed("r1")
        assert BI.set_path(r1, ["ip_sla", "1"], {"settings": [" icmp-echo 2001:db8::9"]})
        assert BI.get_path(r1, ["ip_sla", "1"]) == {"id": "1",
                                                    "settings": [" icmp-echo 2001:db8::9"]}
