"""SDN › Switches (board docs/boards/lab9-sdn.html, artboard A; Lab 9 Objective 2; C2902): the
verify view from stored reads, Configure from NetBox…'s preview, confirm and result, the
templates card's Confirm against a capture…, and Verify now.

The result card and the record it leaves (the operator on the lab's hardware, 2026-11-10): the
result lists each switch with what was sent, each value before and after, Verify with how long
it took and the outcome, "already as intended, nothing sent" where nothing changed, and what it
was built from, each value with where it came from; History's row names the switch in its
Device column and says the same. And in a real browser: with a live redraw held, the card's
"Paused while you review this" is one thin bar and every row is drawn at its full height.

The lab is tests/test_openflow_vendor.py's: the lab's NSOT export committed in a temporary
repository, its switches answered by their 2026-11-06 masked captures through the real
`open_ssh` and its guard, the controller a fake driver's switch list. Every test asserts on what
the screen drew AND on state: the record kept, what each switch was sent, what was committed, or
that no session was opened at all.
"""

import re
from html import unescape

import pytest

from modules import csp
from modules.sdn import flow_intent
from modules.sdn import openflow_config as OC
from modules.sdn import openflow_templates as T
from tests.test_openflow_config import Controller
from tests.test_openflow_vendor import (ACTOR, DPIDS, LIST, Switch, SwitchConn, _commit_export,
                                        _confirm, _session, net,  # noqa: F401 - the fixtures
                                        netmiko_fake)

BASE = "/v2/sdn/switches"


def _through(client, path, data=None):
    """POST Configure from NetBox…'s preview or confirm, which answers at once with its job's
    card (C3082); wait for the job the card names and return what the job's route draws once
    it ended. A card naming no job (refused in the request) is returned as it is."""
    from modules.nsot import capture_job

    r = client.post(path, data=data)
    html = r.get_data(as_text=True)
    found = re.search(r'data-of-job="([0-9a-f]{32})"', html)
    if not found:
        return r
    assert capture_job.wait(found.group(1), 30), f"{path}'s job did not end in 30 s"
    # The card's own redraw: the URL it asks again when its job announces.
    (again,) = re.findall(r'hx-get="([^"]*/configure/job/[0-9a-f]{32}[^"]*)"', html)
    return client.get(unescape(again))


@pytest.fixture
def tab(net, monkeypatch):  # noqa: F811 - the fixture, used
    import app as A
    sha = _commit_export()
    listed = {"dpids": [DPIDS["arista-sw1"], 3, 999]}
    monkeypatch.setattr("modules.sdn_page.stored", lambda network: {
        "state": "ok", "value_at": "2026-11-10T03:00:00Z", "failed": "",
        "value": {"controllers": [{"name": "ryu", "switches": [
            {"dpid": d, "dpid_hex": f"{d:016x}"} for d in listed["dpids"]]}]}})
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == LIST)
    opened = []

    def session(dev, fn):
        opened.append(dev["hostname"])
        return _session(dev, fn)
    monkeypatch.setattr("modules.connection.with_temp_connection", session)
    ctl = Controller(lambda: listed["dpids"])
    monkeypatch.setattr(OC, "connection_name", lambda network, values, given="": "ryu")
    monkeypatch.setattr("modules.sdn.connections.driver_for",
                        lambda network, name, **kw: {"ok": True, "driver": ctl})
    monkeypatch.setattr(OC, "VERIFY_PAUSE", 0.0)
    return {"client": A.app.test_client(), "sha": sha, "opened": opened, "listed": listed,
            "ctl": ctl}


def _record(device, outcome, sha, dpid_hex="", source=None):
    row = {
        "id": f"ofcfg-{device}", "actor": ACTOR, "at": "2026-11-10T02:00:00Z",
        "outcome": outcome, "dpid_hex": dpid_hex, "export_sha256": sha,
        "verify": {"checks": [{"name": "x", "state": "pass", "words": "the read-back"}]},
        "response": {"kind": "openflow_config", "device": device, "template": "arista_eos"}}
    if source is not None:
        row["source"] = source
    flow_intent.record_operation(LIST, row)


def _origins(device):
    """*device*'s origins in the committed export, as a configuration made now records them."""
    from modules.nsot import export as X
    from modules.sdn import openflow_values as V
    return V.from_export(X.read(LIST)["export"], device)["origins"]


def _state_cell(html: str, device: str) -> str:
    """*device*'s State cell, as text a person reads (tags dropped, spaces folded)."""
    row = re.search(rf'<tr class="of-row" data-switch="{device}" data-key="sw-{device}">(.*?)</tr>',
                    html, re.S).group(1)
    cell = re.search(r'<td data-l="State">(.*?)</td>', row, re.S).group(1)
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", cell)).split())


def _groups(html: str) -> dict:
    out = {}
    for m in re.finditer(r'<tbody class="of-group" data-state="([a-z_]+)" data-key="grp-\1">(.*?)</tbody>', html,
                         re.S):
        out[m.group(1)] = re.findall(r'data-switch="([^"]+)"', m.group(2))
    return out


def _fields(html: str) -> dict:
    out = {}
    for m in re.finditer(r'<input type="hidden" name="([a-z_0-9]+)" value="([^"]*)"', html):
        out.setdefault(m.group(1), []).append(unescape(m.group(2)))
    return out


# --------------------------------------------------------------------------- the view

class TestTheVerifyView:
    def test_every_marked_switch_is_drawn_grouped_by_state_from_stored_reads(self, tab):
        _record("arista-sw1", "verified", tab["sha"], f"{DPIDS['arista-sw1']:016x}")
        _record("procurve-sw", "rolled_back", tab["sha"])
        r = tab["client"].get(f"{BASE}?list={LIST}")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert _groups(html) == {"differs": ["procurve-sw"],
                                 "not_configured": ["arista-sw2", "ovs2"],
                                 "connected": ["arista-sw1", "ovs1"]}
        text = unescape(html)
        assert "<strong>5</strong> marked for OpenFlow in NetBox" in text
        assert "<strong>1</strong> seen by the controller, not in NetBox" in text
        assert "00000000000003e7" in text and 'aria-current="page">Switches</a>' in text
        assert "IPv4 controller only" in text and "nmas:sdn from:body" in html
        # The effect: drawing the view opened no session to any switch and recorded nothing.
        assert tab["opened"] == [] and tab["ctl"].reads == 0
        assert len(flow_intent.operations(LIST)["rows"]) == 2

    def test_a_host_with_a_marked_port_is_no_switch(self, tab, monkeypatch):
        """C2608: the machine a controller runs on holds an interface tagged openflow too. Its
        role's kind is host, so it is drawn in no state and counted in none."""
        from tests.test_openflow_vendor import ROWS
        before = _groups(tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True))
        assert "arista-sw2" in before["not_configured"]
        monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [
            dict(d, role="host") if d["hostname"] == "arista-sw2" else dict(d) for d in ROWS])
        html = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert _groups(html) == dict(before, not_configured=[
            n for n in before["not_configured"] if n != "arista-sw2"])
        drawn = sum(len(v) for v in before.values())
        (marked,) = re.findall(r"<strong>(\d+)</strong> marked for OpenFlow", html)
        assert int(marked) == drawn - 1
        from modules import sdn_switches_page
        view = sdn_switches_page.switches_view(LIST)
        assert "arista-sw2" not in {r["name"] for r in view["rows"]}
        assert view["total"] == drawn - 1

    def test_a_configuration_s_outcome_is_said_in_words(self, tab):
        """C2911's shots: a rolled-back switch's Last configured said "rolled_back 38 d ago",
        and its detail "by op: rolled_back", the record's own slug; both now say it in words,
        as the result card does."""
        _record("procurve-sw", "rolled_back", tab["sha"])
        html = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        m = re.search(r'<tr class="of-row" data-switch="procurve-sw" [^>]*>(.*?)</tr>\s*'
                      r'<tr class="of-detail-row"[^>]*>(.*?)</tr>', html, re.S)   # C4561
        text = " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group(1) + m.group(2))).split())
        assert "rolled_back" not in text, text
        assert text.count("rolled back") == 2, text
        # The words are the screen's alone: the record keeps its own outcome, and drawing the
        # view opened no session to any switch.
        assert [r["outcome"] for r in flow_intent.operations(LIST)["rows"]] == ["rolled_back"]
        assert tab["opened"] == [] and tab["ctl"].reads == 0

    def test_the_switches_and_the_templates_are_sections_with_no_box(self, tab):
        """Stage 5 step 6 (the same layout pattern as SDN's other tabs): the switches, grouped,
        and the OpenFlow templates are sections the stylesheet draws with no box; drawing the
        view opens no session and asks no controller."""
        import os
        import re
        html = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert '<section class="card of-switches"' in html
        assert '<section class="card of-templates"' in html
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "static", "css", "nmas-v2.css"), encoding="utf-8") as fh:
            css = fh.read()
        rule = re.search(r"#sdn > \.card\.of-switches, #sdn > \.card\.of-templates \{([^}]*)\}",
                         css)
        assert rule and "background: none" in rule.group(1) and "border: 0" in rule.group(1)
        assert tab["opened"] == [] and tab["ctl"].reads == 0

    def test_an_export_committed_since_a_configuration_draws_it_as_differing(self, tab):
        _record("arista-sw1", "verified", "f" * 64, f"{DPIDS['arista-sw1']:016x}")
        html = tab["client"].get(f"{BASE}/view?list={LIST}").get_data(as_text=True)
        # The operator, the Lab 9 sitting (2026-11-10): it is NetBox that changed, and the
        # row says so, never "Differs from intent" as though the switch had drifted.
        groups = _groups(html)
        assert "arista-sw1" in groups["netbox_changed"] and "differs" not in groups
        assert "not the committed one" in unescape(html)
        cell = _state_cell(html, "arista-sw1")
        assert cell.startswith("NetBox changed since configured")
        # This record kept no origins (it is from before they were kept): nothing is guessed.
        assert "which of its values changed is not known" in cell
        assert "fffffff" in cell and tab["sha"][:7] in cell
        assert tab["opened"] == []

    def test_netbox_changed_names_each_value_before_and_after_and_both_exports(self, tab):
        """A switch configured from an earlier export, its record keeping what it was built
        from: the row names the value NetBox changed, before → after, and each export's
        commit. One whose values are the same in both says so; a rollback still differs."""
        from modules.nsot import export as X
        was = [dict(o, **{"is": "192.0.2.9:6653"}) if o["value"] == "controller" else dict(o)
               for o in _origins("arista-sw1")]
        assert [o["is"] for o in _origins("arista-sw1") if o["value"] == "controller"] == \
            ["192.0.2.1:6653"], "the fixture's controller, changed in the record above"
        _record("arista-sw1", "verified", "f" * 64, f"{DPIDS['arista-sw1']:016x}",
                source={"export_sha256": "f" * 64, "export_commit": "a" * 40, "origins": was})
        _record("arista-sw2", "verified", "e" * 64,
                source={"export_sha256": "e" * 64, "export_commit": "b" * 40,
                        "origins": _origins("arista-sw2")})
        _record("procurve-sw", "rolled_back", "d" * 64)
        html = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        groups = _groups(html)
        assert groups["netbox_changed"] == ["arista-sw1", "arista-sw2"]
        assert groups["differs"] == ["procurve-sw"], "a rollback is the switch's, not NetBox's"
        text = unescape(html)
        assert '<strong class="tone-warn">2</strong> NetBox changed since configured' in text
        assert '<strong class="tone-danger">1</strong> differs from intent' in text
        cell = _state_cell(html, "arista-sw1")
        assert cell.startswith("NetBox changed since configured")
        assert "controller : 192.0.2.9:6653 → 192.0.2.1:6653" in cell
        assert "version" not in cell, "a value that did not change is not listed"
        commit = X.last_commit(LIST)["commit"]
        row = re.search(r'data-switch="arista-sw1" data-key="sw-arista-sw1">(.*?)</tr>', html,
                        re.S).group(1)
        assert f"/v2/history?commit={'a' * 40}" in row and ">fffffff</span>" in row
        assert f"/v2/history?commit={commit}" in row and f">{tab['sha'][:7]}</span>" in row
        assert "The switch was not read" in cell
        same = _state_cell(html, "arista-sw2")
        assert "none of the values recorded for arista-sw2 changed: NetBox changed elsewhere" \
            in same and "→" not in same
        assert _state_cell(html, "procurve-sw") == "Differs from intent"
        # The filter narrows to the new state, and the view read no switch.
        only = tab["client"].get(f"{BASE}/view?list={LIST}&state=netbox_changed")
        assert _groups(only.get_data(as_text=True)) == {
            "netbox_changed": ["arista-sw1", "arista-sw2"]}
        assert tab["opened"] == [] and tab["ctl"].reads == 0

    @pytest.mark.parametrize("query,want", [
        ("state=not_configured", {"not_configured": ["arista-sw1", "arista-sw2", "ovs2",
                                                     "procurve-sw"]}),
        # ovs2 is not in the network's inventory, so it has no driver and no platform.
        ("platform=ovs", {"connected": ["ovs1"]}),
        ("q=arista-sw2", {"not_configured": ["arista-sw2"]}),
        ("q=0000000000000003", {"connected": ["ovs1"]})])
    def test_search_and_the_two_filters_narrow_the_rows(self, tab, query, want):
        html = tab["client"].get(f"{BASE}/view?list={LIST}&{query}").get_data(as_text=True)
        assert _groups(html) == want
        assert tab["opened"] == []

    def test_no_committed_export_names_the_export_card_and_draws_no_switch(self, tab, net):
        from modules.nsot.repo import git
        git(str(net / "config_repo"), "rm", "-q", "nsot/export.json")
        git(str(net / "config_repo"), "commit", "-q", "-m", "gone")
        html = unescape(tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True))
        assert "has no committed NSOT export" in html and "Export it from NetBox on SDN › Apps" \
            in html
        assert _groups(html) == {} and tab["opened"] == []

    def test_no_export_and_no_controller_are_one_sentence_each_with_its_link(self, tab, net,
                                                                              monkeypatch):
        """Stage 5 step 6 (the survey's Switches line: "merge the banners"): with no export
        and no SDN controller set, one notice says both, each with where to make it, never the
        shared reader's "is not configured for … nothing is set for it there"; no device is
        opened."""
        import re

        from modules.nsot.repo import git
        git(str(net / "config_repo"), "rm", "-q", "nsot/export.json")
        git(str(net / "config_repo"), "commit", "-q", "-m", "gone")
        monkeypatch.setattr("modules.sdn_page.stored", lambda network: {
            "state": "not_configured", "value": None, "value_at": "", "failed": "",
            "why": (f"SDN controllers is not configured for {network}: nothing is set for it "
                    "there, and it takes nothing from Default, so there is nothing to read")})
        html = unescape(tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True))
        # C4399: the state is the sentence under the tabs, as Policies draws it, never a box.
        notes = re.findall(r'<div class="notice[^"]*"[^>]*>.*?</div>', html, re.S)
        assert not [n for n in notes if "NSOT export" in n or "controller" in n], notes
        about = re.findall(r'<p class="doc-summary" data-said data-sdn-unset>.*?</p>', html, re.S)
        assert len(about) == 1, about
        text = re.sub(r"<[^>]+>", "", about[0])
        # Where a controller is added: Settings › Integrations (the Controllers tab's own link).
        assert "No switch is listed:" in text and "add one in Settings › Integrations" in text, \
            text
        assert f"/v2/settings/network/{LIST}?tab=integrations#sdn-card" in about[0], about[0]
        assert "nothing is set for it there" not in html
        assert _groups(html) == {} and tab["opened"] == []


class TestWhatNetBoxChanged:
    """`netbox_moved`: the two exports' values compared, never the switch; an IPv6 controller
    beside an IPv4 one (docs/IPV6_PARITY.md)."""

    @pytest.mark.parametrize("before,after", [
        ("192.0.2.9:6653", "192.0.2.1:6653"),
        ("[2001:db8::9]:6653", "[2001:db8::1]:6653"),
        ("192.0.2.9:6653", "[2001:db8::1]:6653")], ids=["ipv4", "ipv6", "ipv4 to ipv6"])
    def test_a_changed_controller_is_named_before_and_after(self, before, after):
        from modules import sdn_switches_page as P
        record = {"export_sha256": "f" * 64, "source": {
            "export_sha256": "f" * 64, "export_commit": "a" * 40, "origins": [
                {"value": "controller", "is": before, "from": "NetBox Service 'openflow'"},
                {"value": "version", "is": "1.3", "from": "the config context"},
                {"value": "DPID", "is": "", "from": "custom field openflow_datapath_id"}]}}
        now = [{"value": "controller", "is": after, "from": "NetBox Service 'openflow'"},
               {"value": "version", "is": "1.3", "from": "Mercury's default"},
               {"value": "DPID", "is": "", "from": "custom field openflow_datapath_id"},
               {"value": "OpenFlow VLAN", "is": "200", "from": "the untagged VLAN"}]
        got = P.netbox_moved("lab9", record, "c" * 64, "b" * 40, now)
        assert got["known"] and got["changes"] == [
            {"value": "controller", "before": before, "after": after},
            {"value": "OpenFlow VLAN", "before": "not given", "after": "200"}]
        assert (got["from_sha"], got["from_commit"], got["to_sha"], got["to_commit"]) == \
            ("f" * 64, "a" * 40, "c" * 64, "b" * 40)

    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_c3053_a_changed_datapath_id_and_protected_set_are_named(self, family):
        """C3053: a datapath id NetBox changed, and an interface it newly protects, each read
        as their own change (the id never printed), never "NetBox changed elsewhere"; an
        IPv6-managed switch beside an IPv4 one."""
        from modules import sdn_switches_page as P
        from modules.sdn import openflow_values as V
        from tests.test_openflow_config import CTL, _device, _iface, _service

        ip4, ip6 = (("192.0.2.21/24", None) if family == "ipv4"
                    else (None, "2001:db8::21/64"))
        addr = ip4 or ip6
        mgmt = _iface("eth0", tag=False, vid=10, addr=addr)

        def got(dpid, eth3):
            ifaces = [mgmt, _iface("eth1"), _iface("eth2"), eth3]
            out = V.from_netbox(_device(ip4=ip4, ip6=ip6, cf={"openflow_datapath_id": dpid}),
                                ifaces, [_service()], CTL)
            return out["origins"]
        then = got("0000AABBCCDDEE01", _iface("eth3", tag=False))
        now = got("0000AABBCCDDEE02", dict(_iface("eth3", tag=False), mgmt_only=True))
        record = {"export_sha256": "f" * 64, "source": {"export_sha256": "f" * 64,
                                                        "origins": then}}
        moved = P.netbox_moved("lab9", record, "c" * 64, "b" * 40, now)
        assert moved["known"] and moved["changes"] == [
            {"value": "DPID", "before": "the id it was configured with",
             "after": "a different id (neither is printed)"},
            {"value": "protected", "before": "eth0", "after": "eth0, eth3"}], moved
        said = repr(moved) + repr(V.origin_words(now))
        assert "aabbccddee0" not in said.lower(), "a datapath id is never printed"
        # The same id and set: nothing changed for this switch.
        assert P.netbox_moved("lab9", record, "c" * 64, "b" * 40, then)["changes"] == []
        # A record kept before the protected set and the id's digest were: neither is a change.
        old = [dict((k, v) for k, v in o.items() if k != "digest") for o in then
               if o["value"] != "protected"]
        assert P.netbox_moved("lab9", {"export_sha256": "f" * 64, "source": {
            "origins": old}}, "c" * 64, "b" * 40, now)["changes"] == []

    def test_a_record_that_kept_no_origins_guesses_nothing(self):
        from modules import sdn_switches_page as P
        got = P.netbox_moved("lab9", {"export_sha256": "f" * 64}, "c" * 64, "b" * 40,
                             [{"value": "controller", "is": "192.0.2.1:6653", "from": "x"}])
        assert got["known"] is False and got["changes"] == [] and got["from_commit"] == ""

    @pytest.mark.parametrize("record,want", [
        ({"outcome": "rolled_back", "export_sha256": "f" * 64}, "differs"),
        ({"outcome": "rollback_failed", "export_sha256": "c" * 64}, "differs"),
        ({"outcome": "verified", "export_sha256": "f" * 64}, "netbox_changed"),
        ({"outcome": "unverified", "export_sha256": "f" * 64}, "netbox_changed"),
        ({"outcome": "verified", "export_sha256": "c" * 64}, "connected"),
        (None, "connected")])
    def test_a_failure_is_the_switch_s_and_a_moved_export_is_netbox_s(self, record, want):
        from modules import sdn_switches_page as P
        assert P.state_of(record, 7, {7}, "c" * 64) == want


def _ports_cell(html: str, device: str) -> str:
    """*device*'s Ports line in its detail (the row under its switch, C4561), as text a person
    reads, and its state."""
    row = re.search(rf'<tr class="of-detail-row" id="of-detail-{device}" data-key="swd-{device}">'
                    r'(.*?)</tr>', html, re.S).group(1)
    m = re.search(r'<dt>Ports</dt><dd data-ports="([^"]+)">(.*?)</dd>', row, re.S)
    text = " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())
    return m.group(1), text.replace(" ,", ",")


class TestThePortsOfASwitch:
    """C2686: SDN › Switches draws each listed switch's ports, link and admin state, from the
    SDN reader's stored port descriptions (LINK_DOWN and PORT_DOWN, never LIVE), with how it
    is read on hover; a read that failed, a driver that reads none and a store from before the
    read are each said, never drawn as every port up."""

    def test_each_ports_state_is_drawn_from_the_stored_read(self, tab, monkeypatch):
        from modules.nsot import export as X
        from modules.sdn import openflow_values as V
        a1, a2 = DPIDS["arista-sw1"], DPIDS["arista-sw2"]
        tab["listed"]["dpids"] = [a1, a2, 3]
        # Each Arista's datapath id, from its configuration's record.
        _record("arista-sw1", "verified", tab["sha"], f"{a1:016x}")
        _record("arista-sw2", "verified", tab["sha"], f"{a2:016x}")
        of_port = V.from_export(X.read(LIST)["export"], "arista-sw1")["values"]["ports"][0]
        ports = [{"port_no": 1, "name": of_port, "link_up": False, "admin_up": True},
                 {"port_no": 2, "name": "Ethernet40", "link_up": True, "admin_up": True},
                 {"port_no": 3, "name": "Ethernet41", "link_up": False, "admin_up": False},
                 {"port_no": 4, "name": "Ethernet42", "link_up": True, "admin_up": True}]
        switches = [
            {"dpid": a1, "dpid_hex": f"{a1:016x}", "port_desc": ports, "port_desc_error": ""},
            {"dpid": a2, "dpid_hex": f"{a2:016x}", "port_desc": None,
             "port_desc_error": "the switch did not answer in 1 s"},
            {"dpid": 3, "dpid_hex": f"{3:016x}", "port_desc": None, "port_desc_error": ""}]
        monkeypatch.setattr("modules.sdn_page.stored", lambda network: {
            "state": "ok", "value_at": "2026-11-10T03:00:00Z", "failed": "",
            "value": {"controllers": [{"name": "ryu", "last_good_at": "2026-11-10T03:00:00Z",
                                       "switches": switches}]}})
        html = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        state, words = _ports_cell(html, "arista-sw1")
        assert state == "read" and words.startswith(
            f"4 ports: 2 up · link down: {of_port} (OpenFlow) · admin down: Ethernet41, read"), \
            words
        assert 'title="Read from the switch&#39;s port descriptions' in html
        assert _ports_cell(html, "arista-sw2") == (
            "could not read", "could not be read: the switch did not answer in 1 s, at "
            + _ports_cell(html, "arista-sw2")[1].split(", at ", 1)[1])
        assert _ports_cell(html, "ovs1") == (
            "not declared", "not read: its controller's driver reads no port descriptions")
        # A switch the controller does not list, and a store from before the read.
        assert _ports_cell(html, "procurve-sw")[0] == "not listed"
        switches[2].pop("port_desc")
        switches[2].pop("port_desc_error")
        again = tab["client"].get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert _ports_cell(again, "ovs1") == (
            "not read yet", "not read yet: the controllers' next read reads them")
        # Drawing it asked no switch and no controller.
        assert tab["opened"] == [] and tab["ctl"].reads == 0


# --------------------------------------------------------------------------- configure

class TestConfigureFromNetBox:
    def test_previewed_confirmed_by_hash_sent_verified_and_recorded(self, tab, monkeypatch):
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        c = tab["client"]
        r = _through(c, f"{BASE}/configure/preview", data={"list": LIST, "device": "arista-sw1"})
        html = unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and "Configure OpenFlow on 1 switch" in html
        assert "   controller tcp:192.0.2.1:6653" in html and "no openflow" in html
        assert tab["sha"][:7] in html and sw.sets == []
        f = _fields(r.get_data(as_text=True))
        done = _through(c, f"{BASE}/configure/confirm", data={"list": LIST, "hash": f["hash"][0],
                                                         "plan": f["plan"]})
        out = unescape(done.get_data(as_text=True))
        assert done.status_code == 200 and "Configured 1 of 1" in out and "verified" in out
        assert "not saved to the startup configuration" in out
        assert len(sw.sets) == 1 and sw.sets[0][0] == "interface Ethernet18" and not sw.saved
        (row,) = flow_intent.operations(LIST)["rows"]
        assert row["outcome"] == "verified" and row["response"]["device"] == "arista-sw1"
        assert row["export_sha256"] == tab["sha"] and row["actor"]

    def test_an_aristas_preview_holds_one_bind_line_and_names_the_read_back(self, tab,
                                                                          monkeypatch):
        """C2996, C2779: the preview shows the exact line, and what Verify reads back."""
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        html = unescape(_through(tab["client"], f"{BASE}/configure/preview", data={
            "list": LIST, "device": "arista-sw1"}).get_data(as_text=True))
        assert html.count("   bind interface ") == 1 and "   bind interface Et18-19\n" in html
        assert sw.sets == [] and not sw.saved, "a preview sends the switch nothing"
        assert ("the controller's switch list holds its datapath id within 12 s; its own show "
                "openflow says intent's OpenFlow version is negotiated; the switch's "
                "own show openflow lists the program's bound interfaces</dd>") in html

    def test_c2780_the_preview_says_why_each_line_is_there_and_every_port_it_takes(
            self, tab, monkeypatch):
        """C2780: beside the exact program, each rendered line with why it is there (11b(e),
        the template's own words) and every port the instance takes, with why (the render's
        `takes`); the program itself is drawn once, verbatim, and nothing is sent."""
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        html = unescape(_through(tab["client"], f"{BASE}/configure/preview", data={
            "list": LIST, "device": "arista-sw1"}).get_data(as_text=True))
        assert re.search(r"<dt>Takes</dt><dd><span class=\"mono\">Ethernet18</span> \(tagged "
                         r"openflow in NetBox\)", html), html[-3000:]
        why = re.search(r'<table class="table of-why"><tbody>(.*?)</tbody>', html, re.S)
        assert why and "LLDP off on Ethernet18: the controller discovers links itself" in \
            why.group(1), html[-3000:]
        assert "<td class=\"mono small\">bind interface Et18-19</td>" in why.group(1)
        assert html.count("   bind interface ") == 1, "the program is drawn once, verbatim"
        assert sw.sets == [] and not sw.saved, "a preview sends the switch nothing"

    def test_a_switch_on_a_draft_template_is_previewed_as_not_sent(self, tab):
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        r = _through(tab["client"], f"{BASE}/configure/preview",
                               data={"list": LIST, "device": "arista-sw1"})
        html = unescape(r.get_data(as_text=True))
        assert "Nothing to configure" in html and "Not sent" in html
        assert "its template arista_eos is a draft" in html and 'name="plan"' not in html
        assert sw.sets == [] and flow_intent.operations(LIST)["rows"] == []

    def test_a_confirm_not_bound_to_the_preview_is_refused_naming_both(self, tab, monkeypatch):
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        c = tab["client"]
        f = _fields(_through(c, f"{BASE}/configure/preview",
                           data={"list": LIST, "device": "arista-sw1"}).get_data(as_text=True))
        r = _through(c, f"{BASE}/configure/confirm", data={"list": LIST, "hash": "0" * 64,
                                                      "plan": f["plan"]})
        html = unescape(r.get_data(as_text=True))
        assert r.status_code == 409 and "Nothing was configured" in html
        assert "000000000000" in html and f["hash"][0][:12] in html
        assert sw.sets == [] and flow_intent.operations(LIST)["rows"] == []

    def test_a_switch_that_moved_since_the_preview_is_refused_by_itself(self, tab, monkeypatch):
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        c = tab["client"]
        f = _fields(_through(c, f"{BASE}/configure/preview",
                           data={"list": LIST, "device": "arista-sw1"}).get_data(as_text=True))
        sw.running = "hostname x\ninterface Ethernet18\n   no lldp transmit\n   no lldp receive\n"
        out = unescape(_through(c, f"{BASE}/configure/confirm", data={
            "list": LIST, "hash": f["hash"][0], "plan": f["plan"]}).get_data(as_text=True))
        assert "Configured 0 of 1" in out and "moved since the preview" in out
        assert sw.sets == []

    def test_an_ovs_bridge_previews_its_whole_transaction_then_already_as_intended(
            self, tab, monkeypatch):
        """The preview card of an Open vSwitch server (the operator, the Lab 9 sitting): it
        draws the exact `ovs-vsctl` transaction, which is byte for byte what the confirm
        then sends; and a bridge that needs nothing previews as "already as intended",
        "nothing is sent", with no program drawn and nothing sent on its confirm."""
        from modules import discovery
        from modules.nsot import reads
        from modules.sdn import ovs
        from tests.test_openflow_config import FakeOvs, Server
        fake = FakeOvs()
        monkeypatch.setattr("modules.connection.with_temp_connection", Server(fake))
        monkeypatch.setattr("modules.commands.run_device_command",
                            lambda conn, c, **kw: "Bridge br0\n")
        run = reads.run(LIST, ["ovs1"], ["sudo -n ovs-vsctl show"], ACTOR,
                        session=lambda dev, fn: fn(None))
        assert T.confirm(LIST, "ovs", discovery.capture_name(
            "ovs1", "sudo -n ovs-vsctl show", run["id"]), ACTOR, "access-assertion")["ok"]
        c = tab["client"]

        def writes():
            return [x for x in fake.sent if ovs.write_refusal(x) == ""]
        r = _through(c, f"{BASE}/configure/preview", data={"list": LIST, "device": "ovs1"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "ovs1 · Open vSwitch (one OVSDB transaction)" in html
        (program,) = re.findall(r'<pre class="mono small of-program"[^>]*>(.*?)</pre>', html, re.S)
        program = unescape(program)
        assert program.startswith("sudo -n ovs-vsctl --may-exist add-br ")
        assert " -- set-controller " in program and "tcp:192.0.2.1:6653" in program
        assert "already as intended" not in html and writes() == [], "a preview sends nothing"
        f = _fields(html)
        # (The controller of the fixture lists datapath 3, the one NetBox gives ovs1.)
        done = _through(c, f"{BASE}/configure/confirm", data={"list": LIST, "hash": f["hash"][0],
                                                         "plan": f["plan"]})
        assert "Configured 1 of 1" in done.get_data(as_text=True)
        assert writes() == [program], "what the preview drew is what was sent, byte for byte"
        # The bridge now reads as its program sets it: the next preview says so.
        again = unescape(_through(c, f"{BASE}/configure/preview", data={
            "list": LIST, "device": "ovs1"}).get_data(as_text=True))
        assert "already as intended</span>" in again
        assert ("ovs1 already reads as its program sets it: nothing is sent; Verify still "
                "reads it back and the controller's switch list") in again
        assert 'class="mono small of-program"' not in again and "<dt>Changes</dt>" not in again
        f = _fields(again)
        out = unescape(_through(c, f"{BASE}/configure/confirm", data={
            "list": LIST, "hash": f["hash"][0], "plan": f["plan"]}).get_data(as_text=True))
        assert "already as intended, nothing sent" in out and writes() == [program]

    def _configure(self, tab, monkeypatch, devices):
        """Preview then confirm *devices* through the two routes; the result card's text."""
        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        c = tab["client"]
        f = _fields(_through(c, f"{BASE}/configure/preview", data={
            "list": LIST, "device": devices}).get_data(as_text=True))
        done = _through(c, f"{BASE}/configure/confirm", data={"list": LIST, "hash": f["hash"][0],
                                                         "plan": f["plan"]})
        assert done.status_code == 200
        return unescape(done.get_data(as_text=True))

    def test_the_result_lists_each_switch_sent_before_and_after_verify_and_source(
            self, tab, monkeypatch):
        """arista-sw1 blank (its whole layer sent) and arista-sw2, managed over IPv6, as
        captured (nothing to change): a row each, and the record keeps what the card says."""
        from modules.nsot import export as X
        blank = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        same = SwitchConn.at["2001:db8::6"] = Switch("arista-sw2.txt")
        tab["listed"]["dpids"] = [DPIDS["arista-sw1"], DPIDS["arista-sw2"]]
        out = self._configure(tab, monkeypatch, ["arista-sw1", "arista-sw2"])
        assert "Configured 2 of 2" in out
        rows = dict(re.findall(
            r'<tbody class="of-result-row" data-switch="([^"]+)"[^>]*>(.*?)</tbody>', out, re.S))
        assert sorted(rows) == ["arista-sw1", "arista-sw2"]
        sent = rows["arista-sw1"]
        # What was sent, and each value before and after.
        assert "11 lines" in sent and "   controller tcp:192.0.2.1:6653" in sent
        assert 'controllers</span>: none → tcp:192.0.2.1:6653' in sent
        assert 'bound</span>: none → Ethernet18, Ethernet19' in sent
        assert 'enabled</span>: no → yes' in sent
        # Verify, with how long it took, its checks' words under the record's details.
        assert re.search(r"4 of 4 checks passed in \d+\.\d s", sent)
        assert "<summary>Details for the record</summary>" in sent
        # What it was built from: the export and its commit as links, each value's origin.
        commit = X.last_commit(LIST)["commit"]
        assert f'href="/v2/sdn/apps?list={LIST}#nsot-export"' in sent
        assert f"NSOT export <span class=\"mono\">{tab['sha'][:7]}</span>" in sent
        assert f"/v2/history?commit={commit}" in sent and f">{commit[:7]}</span>" in sent
        assert ("controller 192.0.2.1:6653 from NetBox Service 'openflow' on controller (its "
                "device's primary IPv4 address)") in sent
        assert ("version 1.3, transport tcp, fail_mode secure from the device's config context "
                "(key openflow)") in sent
        assert "ports Ethernet18, Ethernet19 from interfaces tagged openflow" in sent
        # Nothing changed on the second: said so, and nothing was sent to it.
        kept = rows["arista-sw2"]
        assert "already as intended, nothing sent" in kept and "no value changed" in kept
        assert 'class="of-change"' not in kept and "What was sent" not in kept
        assert len(blank.sets) == 1 and same.sets == []
        # The record keeps the source and the changes the card drew.
        by = {r["response"]["device"]: r for r in flow_intent.operations(LIST)["rows"]}
        one = by["arista-sw1"]
        assert one["source"]["export_sha256"] == tab["sha"]
        assert one["source"]["export_commit"] == commit
        assert {"value": "controllers", "before": "none",
                "after": "tcp:192.0.2.1:6653"} in one["changes"]
        assert {"value": "ports", "is": "Ethernet18, Ethernet19",
                "from": "interfaces tagged openflow"} in one["source"]["origins"]
        assert by["arista-sw2"]["changes"] == [] and by["arista-sw2"]["sent"] == []
        assert isinstance(one["verify"]["seconds"], float) and one["verify"]["at"]

    def test_history_names_the_switch_and_says_what_it_was_built_from(self, tab, monkeypatch):
        """The record a configure leaves, read on History: the switch in the Device column,
        one readable line, the source and each value before and after in the row, and the
        identifiers under its details."""
        from modules.nsot import export as X
        SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        self._configure(tab, monkeypatch, ["arista-sw1"])
        r = tab["client"].get(f"/v2/history?kind=sdn&list={LIST}")
        html = unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and html.count('data-kind="sdn"') == 1
        # The one row: from its opening tag to the list's foot.
        start = html.index('data-kind="sdn"')
        row = html[start:html.index('<div class="tl-foot"', start)]
        summary = row.split("</summary>", 1)[0]
        assert re.search(r'<span class="hist-dev">\s*arista-sw1\s*</span>', summary), summary
        assert "fleet" not in summary
        assert "OpenFlow configuration on arista-sw1: 11 lines sent, verified" in summary
        # No identifier in the one line: the datapath sits under the record's details.
        dpid = f"{DPIDS['arista-sw1']:016x}"
        assert dpid not in summary
        body = row.split("</summary>", 1)[1]
        assert "<summary>Details for the record</summary>" in body
        assert body.index("Details for the record") < body.index(dpid)
        commit = X.last_commit(LIST)["commit"]
        assert f'href="/v2/sdn/apps?list={LIST}#nsot-export"' in body
        assert f"/v2/history?commit={commit}" in body
        assert "ports Ethernet18, Ethernet19 from interfaces tagged openflow" in body
        assert 'controllers</span>: none → tcp:192.0.2.1:6653' in body
        assert re.search(r"Verify: 4 of 4 checks passed in \d+\.\d s", body)
        # The commit's link opens that commit's own row on History.
        linked = unescape(tab["client"].get(
            f"/v2/history?commit={commit}&since=&list={LIST}").get_data(as_text=True))
        assert "NSOT export: " in linked and "No row of commit" not in linked
        # And the switch's own History draws its configuration.
        from modules import history_sources as H
        from modules.nsot import listref
        (mine,) = H.sdn_operations({"device": "arista-sw1", "ref": listref.resolve(LIST),
                                    "limit": 50, "since": None, "until": None,
                                    "members": None})["events"]
        assert mine["devices"] == ["arista-sw1"]
        assert H.sdn_operations({"device": "ovs1", "ref": listref.resolve(LIST), "limit": 50,
                                 "since": None, "until": None, "members": None})["events"] == []


# --------------------------------------------------------------------------- in a browser

#: A card's own measurements: the paused note's height, and every box inside the card that
#: scrolls its content vertically (more content than its own height shows).
CARD_JS = """
var card = document.querySelector(arguments[0]);
var note = card.querySelector(':scope > .held-note');
var cut = [], all = card.querySelectorAll('*');
for (var i = 0; i < all.length; i++) {
  var e = all[i];
  if (e.scrollHeight > e.clientHeight + 1 && getComputedStyle(e).overflowY !== 'visible')
    cut.push((e.className || e.tagName) + ' shows ' + e.clientHeight + ' of ' + e.scrollHeight);
}
return {note: note ? Math.round(note.getBoundingClientRect().height) : -1, cut: cut,
        card: Math.round(card.getBoundingClientRect().height)};
"""
#: The note is one line of 12 px words and a small button (31 px measured, 2026-11-10); a
#: second line at a narrow width is still under this.
NOTE_BAR = 64
SETTLED = ("return !!window.htmx && !document.querySelector("
           "'.htmx-swapping, .htmx-settling, .htmx-request')")


def held_card(b, card):
    """An SDN announcement arriving while *card* is open: the redraw is held and the card
    says so. The card's measurements (`CARD_JS`) once the note is drawn."""
    b.wait_for(SETTLED, 20)
    b.js("document.body.dispatchEvent(new CustomEvent('nmas:sdn')); return 1")
    b.wait_for(f"return !!document.querySelector('{card} > .held-note')", 15)
    b.wait_for(SETTLED, 20)
    return b.js(CARD_JS, card)


def assert_drawn_whole(got, where):
    """The operator's two sentences (2026-11-10): the note "must be one thin inline bar", and
    "Draw every row at full height, with no inner scroll"."""
    assert 0 < got["note"] <= NOTE_BAR, (where, got)
    assert got["cut"] == [], (where, got)


def test_a_held_preview_and_result_draw_every_row_and_the_note_as_one_thin_bar(tab,
                                                                              monkeypatch):
    """In a real browser, at 1280: Configure from NetBox… on one blank switch, an announcement
    held on the preview and again on the result. Measured before the fix (2026-11-10): the
    note stood 114 px tall over the result and its table showed 44 px of 127, the headings
    alone."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    _confirm(monkeypatch, "arista-sw1", "arista_eos")
    sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
    tab["listed"]["dpids"] = [DPIDS["arista-sw1"]]
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
            b.go(srv.url(f"{BASE}?list={LIST}"))
            b.wait_for(SETTLED, 20)
            b.click("input[name=device][value=arista-sw1]")
            b.click("button[form=of-config-form]")
            b.wait_for("return !!document.querySelector('#of-config-op input[name=hash]')", 60)
            preview = held_card(b, "#of-config-op")
            b.click("#of-config-op .sdn-op-confirm button[type=submit]")
            b.wait_for("return !!document.querySelector('#of-config-op .table-wrap table')", 60)
            result = held_card(b, "#of-config-op")
            rows = b.js("var t = document.querySelector('#of-config-op .table-wrap');"
                        "var r = t.querySelector('tbody tr').getBoundingClientRect();"
                        "var w = t.getBoundingClientRect();"
                        "var last = t.querySelector('tbody tr td:last-child')"
                        ".getBoundingClientRect();"
                        "return {row: r.bottom <= w.bottom + 1 && r.height > 0,"
                        " fits: t.scrollWidth <= t.clientWidth + 1 && last.right <= w.right + 1,"
                        " words: t.querySelector('tbody').textContent}")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert_drawn_whole(preview, "the preview")
    assert_drawn_whole(result, "the result")
    # The switch's row is inside the table's box, not behind its edge; and at this width the
    # table fits its card, its last column (the outcome) in view with no sideways scroll.
    assert rows["row"] and "arista-sw1" in rows["words"] and "11 lines" in rows["words"]
    assert rows["fits"], rows
    assert len(sw.sets) == 1, "the confirm pressed in the browser sent the program once"


def test_at_phone_width_each_switch_is_a_block_with_its_state_in_view(tab):
    """C2911's shots at phone width: the switches table kept its eight columns and scrolled
    sideways inside its card, each State and Preview the fix… out of view and every name
    broken mid-word. In a real browser at Firefox's narrowest window (488 px, under the
    720 px breakpoint): the table fits its card, and each switch's State is in view."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    _record("procurve-sw", "rolled_back", tab["sha"])
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 488, "height": 900})
            b.go(srv.url(f"{BASE}?list={LIST}"))
            b.wait_for(SETTLED, 20)
            got = b.js("var w = document.querySelector('.of-switches .table-wrap');"
                       "var box = w.getBoundingClientRect(), out = [];"
                       "w.querySelectorAll('td[data-l=State]').forEach(function (c) {"
                       "  var r = c.getBoundingClientRect();"
                       "  if (r.right > box.right + 1 || r.width <= 0) out.push(c.textContent.trim());"
                       "});"
                       "return {inner: window.innerWidth, scroll: w.scrollWidth,"
                       " client: w.clientWidth, states: w.querySelectorAll("
                       "'td[data-l=State]').length, out: out}")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert got["inner"] < 720, got
    assert got["states"] == 5, got
    assert got["scroll"] <= got["client"] + 1 and got["out"] == [], got
    # Drawn from stored reads at any width: no session to a switch, no controller read.
    assert tab["opened"] == [] and tab["ctl"].reads == 0


DETAIL = ("var t = document.querySelector('.of-switches table');"
          "var row = document.querySelector('tr[data-switch=\"procurve-sw\"]');"
          "var d = document.querySelector('[data-keep=\"of-procurve-sw\"]');"
          "var kv = Array.prototype.filter.call(document.querySelectorAll('.of-switches dl'),"
          "  function (x) { return x.textContent.indexOf('never, by Mercury') < 0"
          "    && x.textContent.indexOf('rolled back') >= 0; })[0];"
          "function look() { var r = kv ? kv.getBoundingClientRect() : {width: 0, height: 0};"
          "  return {kv: Math.round(r.width), shown: r.height > 0,"
          "   table: Math.round(t.getBoundingClientRect().width),"
          "   platform: Math.round(row.querySelector('td[data-l=Platform]')"
          "     .getBoundingClientRect().width),"
          "   switch: Math.round(row.querySelector('td[data-l=Switch]')"
          "     .getBoundingClientRect().width),"
          "   under: !!kv && row.nextElementSibling === kv.closest('tr')}; }"
          "var shut = look(); d.open = true; var open = look();"
          "return {shut: shut, open: open, inner: window.innerWidth}")


@pytest.mark.parametrize("width", [1440, 488])
def test_c4561_a_switch_s_detail_opens_as_a_full_width_row_under_it(tab, width):
    """C4561 (C2911's shot `sdn-switches-open-page-1440`): a switch's detail opened inside its
    Switch cell, a column about 150 px wide with every field wrapping, and every other column
    narrowed while it was open; artboard A draws it as a full-width row under the switch. In
    a real browser at 1440 and under the phone breakpoint: closed, the detail is not drawn;
    opened, it is the row right under its switch, about the table's width, and no column of
    the switch's own row changes width."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    _record("procurve-sw", "rolled_back", tab["sha"])
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 900})
            b.go(srv.url(f"{BASE}?list={LIST}"))
            b.wait_for(SETTLED, 20)
            got = b.js(DETAIL)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    shut, opened = got["shut"], got["open"]
    assert not shut["shown"], f"the closed switch's detail is drawn: {got}"
    assert opened["shown"] and opened["under"], f"the detail is not the row under it: {got}"
    assert opened["kv"] >= 0.8 * opened["table"], f"the detail is not the table's width: {got}"
    assert abs(opened["platform"] - shut["platform"]) <= 1 and \
        abs(opened["switch"] - shut["switch"]) <= 1, f"opening it moved a column: {got}"
    assert tab["opened"] == [] and tab["ctl"].reads == 0


# --------------------------------------------------------------------------- the templates card

class TestTheTemplatesCard:
    def _capture(self, monkeypatch, command="show running-config"):
        from modules import discovery
        from modules.nsot import reads
        monkeypatch.setattr("modules.commands.run_device_command",
                            lambda conn, c, **kw: "openflow\n   no shutdown\n")
        r = reads.run(LIST, ["arista-sw1"], [command], ACTOR,
                      session=lambda dev, fn: fn(None))
        return discovery.capture_name("arista-sw1", command, r["id"])

    @staticmethod
    def _picker(page: str, template: str = "arista_eos") -> dict:
        """*template*'s capture picker on the page: ``{"options": [names, in order],
        "selected": [the names drawn selected]}``."""
        m = re.search(rf'<select id="of-cap-{template}"[^>]*>(.*?)</select>', page, re.S)
        if not m:
            return {"options": [], "selected": []}
        opts = re.findall(r'<option value="([^"]+)"( selected)?[^>]*>', m.group(1))
        return {"options": [unescape(n) for n, _s in opts],
                "selected": [unescape(n) for n, s in opts if s]}

    def test_confirm_against_a_capture_commits_bound_to_both_hashes(self, tab, net, monkeypatch):
        c = tab["client"]
        before = unescape(c.get(f"{BASE}?list={LIST}").get_data(as_text=True))
        assert ("Not available: no capture of show running-config from lab9's Arista EOS "
                "devices") in before
        name = self._capture(monkeypatch)
        page = c.get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert f'<option value="{name}" selected' in page
        r = c.post(f"{BASE}/template/preview", data={"list": LIST, "template": "arista_eos",
                                                     "capture": name})
        html = unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and "Confirm arista_eos against a capture" in html
        assert "   bind interface {ports.one_line}" in html
        assert "openflow\n   no shutdown" in html
        f = _fields(r.get_data(as_text=True))
        assert f["template_sha256"] == [T.sha256("arista_eos")]
        done = c.post(f"{BASE}/template/confirm", data={k: v[0] for k, v in f.items()})
        assert "Confirmed arista_eos" in done.get_data(as_text=True)
        s = T.status(LIST, "arista_eos")
        assert s["status"] == T.CONFIRMED and s["capture"] == name
        from modules.nsot.repo import git
        _rc, message, _ = git(str(net / "config_repo"), "log", "-1", "--format=%B")
        assert "OpenFlow template confirmed: arista_eos" in message and "Actor:" in message

    def test_c2543_the_confirmation_keeps_its_capture_s_hash_and_refuses_an_archived_one(
            self, tab, net, monkeypatch):
        """C2543: a capture's answer may move to the archive past the retention period, where
        its text is gone: the committed confirmation keeps the capture's SHA-256 beside its
        name, so what was confirmed against stays named by its hash, and a capture already
        archived is refused at the confirm, nothing committed."""
        import yaml

        from modules import discovery
        name = self._capture(monkeypatch)
        cap = discovery.capture(LIST, name)
        got = T.confirm(LIST, "arista_eos", name, ACTOR, "access")
        assert got["ok"], got
        doc = yaml.safe_load((net / "config_repo" / got["path"]).read_text())
        assert doc["capture"] == name and cap["sha256"] and \
            doc["capture_sha256"] == cap["sha256"], doc
        monkeypatch.setattr(discovery, "capture",
                            lambda network, n: dict(cap, archived=True, text=""))
        again = T.confirm(LIST, "arista_eos", name, ACTOR, "access")
        assert again["ok"] is False and "is archived: read it again" in again["error"], again

    def test_c3054_a_capture_of_another_command_posted_by_hand_is_refused_naming_both(
            self, tab, monkeypatch):
        """C3054: the picker offers only the configuration read's captures; the preview and
        the confirm refuse a capture of another command posted by hand, naming both, and
        nothing is committed. The configuration read's capture still confirms (the control)."""
        c = tab["client"]
        version = self._capture(monkeypatch, "show version")
        r = c.post(f"{BASE}/template/preview", data={"list": LIST, "template": "arista_eos",
                                                     "capture": version})
        said = ("is of 'show version', and the arista_eos template is confirmed against "
                "'show running-config'")
        assert r.status_code == 409 and said in unescape(r.get_data(as_text=True))
        got = T.confirm(LIST, "arista_eos", version, ACTOR, "access")
        assert got["ok"] is False and said in got["error"], got
        assert T.status(LIST, "arista_eos")["status"] == T.DRAFT
        good = T.confirm(LIST, "arista_eos", self._capture(monkeypatch), ACTOR, "access")
        assert good["ok"], good

    def test_a_template_changed_since_the_preview_commits_nothing(self, tab, monkeypatch):
        name = self._capture(monkeypatch)
        c = tab["client"]
        f = _fields(c.post(f"{BASE}/template/preview", data={
            "list": LIST, "template": "arista_eos", "capture": name}).get_data(as_text=True))
        f["template_sha256"] = ["e" * 64]
        r = c.post(f"{BASE}/template/confirm", data={k: v[0] for k, v in f.items()})
        html = unescape(r.get_data(as_text=True))
        assert r.status_code == 409 and "eeeeeeeeeeee" in html and "nothing was committed" in html
        assert T.status(LIST, "arista_eos")["status"] == T.DRAFT

    def test_the_picker_starts_on_the_newest_capture_of_the_configuration_read(
            self, tab, monkeypatch):
        """C3012 (the operator, the Lab 9 sitting): the picker defaulted to the newest capture
        of any command. A template's lines are configuration, so it offers the captures of
        the device's configuration read, newest first, and starts on the newest; a newer
        capture of another command is never the default, and is not offered."""
        c = tab["client"]
        first = self._capture(monkeypatch)
        version = self._capture(monkeypatch, "show version")
        got = self._picker(c.get(f"{BASE}?list={LIST}").get_data(as_text=True))
        assert got == {"options": [first], "selected": [first]}, (got, version)
        newer = self._capture(monkeypatch)
        self._capture(monkeypatch, "show openflow")
        page = c.get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert self._picker(page) == {"options": [newer, first], "selected": [newer]}
        assert "captures of show running-config from its Arista EOS devices, newest first" \
            in unescape(page)
        assert tab["opened"] == []

    def test_no_capture_of_the_command_and_reads_that_cannot_be_read_are_said_apart(
            self, tab, monkeypatch):
        c = tab["client"]
        self._capture(monkeypatch, "show version")
        page = unescape(c.get(f"{BASE}?list={LIST}").get_data(as_text=True))
        row = re.search(r'<td data-l="Template" class="mono">arista_eos</td>(.*?)</tr>', page,
                        re.S).group(1)
        said = " ".join(re.sub(r"<[^>]+>", " ", row).split())
        assert self._picker(page)["options"] == [] and "Confirm against a capture…" in said
        assert ("no capture of show running-config from lab9's Arista EOS devices (1 other "
                "read of them is kept, none of that command): run it on Show commands "
                "first") in said
        # Unreadable is another state than none: the reads could not be read, said with why.

        from modules import discovery
        real = discovery.captures

        def broken(network):
            raise OSError("the reads folder is not readable")
        monkeypatch.setattr("modules.discovery.captures", broken)
        page = unescape(c.get(f"{BASE}?list={LIST}").get_data(as_text=True))
        row = re.search(r'<td data-l="Template" class="mono">arista_eos</td>(.*?)</tr>', page,
                        re.S).group(1)
        said = " ".join(re.sub(r"<[^>]+>", " ", row).split())
        assert ("lab9's saved reads could not be read (OSError: the reads folder is not "
                "readable), so whether lab9 holds a capture of show running-config from its "
                "Arista EOS devices is not known and none is offered") in said
        assert "no capture of" not in said and "<select" not in row
        # Nothing here committed a confirmation: the template is a draft still, and a
        # preview asked by hand with the other read's capture is refused (C3054, naming both
        # commands; the picker stops offering it and the server refuses it) and commits
        # nothing either.
        monkeypatch.setattr("modules.discovery.captures", real)
        version = next(x["name"] for x in discovery.captures(LIST)["captures"]
                       if x["command"] == "show version")
        r = c.post(f"{BASE}/template/preview", data={"list": LIST, "template": "arista_eos",
                                                     "capture": version})
        assert r.status_code == 409 and T.status(LIST, "arista_eos")["status"] == T.DRAFT
        assert T.confirmation(LIST, "arista_eos") is None

    def test_a_changed_template_is_confirmed_again_from_the_picker_s_default(
            self, tab, net, monkeypatch):
        """The re-confirm path: a template confirmed, then changed, is a draft again; its
        picker starts on the newest capture of the command it was confirmed against, a newer
        capture of another command notwithstanding, and confirming from that default commits
        the new confirmation."""
        c = tab["client"]
        first = self._capture(monkeypatch)
        f = _fields(c.post(f"{BASE}/template/preview", data={
            "list": LIST, "template": "arista_eos", "capture": first}).get_data(as_text=True))
        c.post(f"{BASE}/template/confirm", data={k: v[0] for k, v in f.items()})
        assert T.status(LIST, "arista_eos")["status"] == T.CONFIRMED
        assert 'id="of-cap-arista_eos"' not in c.get(f"{BASE}?list={LIST}").get_data(
            as_text=True), "a confirmed template offers no picker"
        was = T._text
        monkeypatch.setattr(T, "_text", lambda name: was(name) + (
            "# a later release's edit\n" if name == "arista_eos" else ""))
        newer = self._capture(monkeypatch)
        self._capture(monkeypatch, "show version")
        page = c.get(f"{BASE}?list={LIST}").get_data(as_text=True)
        assert "confirm it again" in unescape(page)
        got = self._picker(page)
        assert got == {"options": [newer, first], "selected": [newer]}
        r = c.post(f"{BASE}/template/preview", data={"list": LIST, "template": "arista_eos",
                                                     "capture": got["selected"][0]})
        f = _fields(r.get_data(as_text=True))
        assert r.status_code == 200 and f["template_sha256"] == [T.sha256("arista_eos")]
        done = c.post(f"{BASE}/template/confirm", data={k: v[0] for k, v in f.items()})
        assert "Confirmed arista_eos" in done.get_data(as_text=True)
        s = T.status(LIST, "arista_eos")
        assert s["status"] == T.CONFIRMED and s["capture"] == newer

    def test_a_template_confirmed_against_another_read_starts_on_that_read(self):
        """`fitting_captures`: the command the network's earlier confirmation was of comes
        first, then the driver's configuration read; an Open vSwitch server's is its
        `ovs-vsctl show`, a Comware switch's its `display current-configuration`."""
        from modules import discovery
        from modules import sdn_switches_page as P

        def cap(device, driver, command, run):
            return {"name": discovery.capture_name(device, command, run), "device": device,
                    "driver": driver, "command": command, "at": run, "archived": False}
        caps = [cap("sw1", "arista_eos", "show version", "r5"),
                cap("sw1", "arista_eos", "show running-config", "r4"),
                cap("sw1", "arista_eos", "show running-config all", "r3"),
                cap("ovs1", "ovs_linux", "sudo -n ovs-vsctl list-br", "r2"),
                cap("ovs1", "ovs_linux", "sudo -n ovs-vsctl show", "r1"),
                cap("hp1", "hp_comware", "display current-configuration", "r0")]
        plain = P.fitting_captures(["arista_eos"], "", caps)
        assert plain["commands"] == ["show running-config"] and plain["others"] == 2
        assert plain["default"] == "sw1/show_running-config/r4"
        earlier = P.fitting_captures(["arista_eos"], "sw1/show_running-config_all/r0", caps)
        assert earlier["commands"] == ["show running-config all", "show running-config"]
        assert earlier["default"] == "sw1/show_running-config_all/r3"
        assert [c["name"] for c in earlier["offered"]] == [
            "sw1/show_running-config/r4", "sw1/show_running-config_all/r3"]
        ovs = P.fitting_captures(["ovs_linux"], "", caps)
        assert ovs["default"] == "ovs1/sudo_-n_ovs-vsctl_show/r1" and ovs["others"] == 1
        assert P.fitting_captures(["hp_comware"], "", caps)["default"] == \
            "hp1/display_current-configuration/r0"
        none = P.fitting_captures(["arista_eos"], "", caps[:1])
        assert none["default"] == "" and none["offered"] == [] and none["others"] == 1

    def test_every_template_s_driver_has_a_configuration_read_on_its_capture_list(self):
        """The picker's question needs an answer for every template: each driver a template
        is for names its configuration read, and that read is on the driver's own capture
        list (so Show commands can run it)."""
        from modules import discovery
        drivers = [(n, d) for n in T.names() for d in T.load(n).get("drivers") or []]
        assert len(drivers) >= 7, "floor: the five templates' drivers"
        for name, driver in drivers:
            command = discovery.config_command(driver)
            assert command and command in discovery.commands_for(driver), (name, driver)
        assert discovery.config_command("linux") == "", "a host has no OpenFlow template"


# --------------------------------------------------------------------------- verify now

class TestVerifyNow:
    def test_where_the_readers_do_not_run_it_says_so(self, tab):
        r = tab["client"].post(f"{BASE}/verify", data={"list": LIST})
        assert r.status_code == 409 and "Couldn't read now" in r.get_data(as_text=True)
        assert tab["ctl"].reads == 0

    def test_it_asks_the_sdn_reader_to_read_now(self, tab, monkeypatch):
        asked = []
        monkeypatch.setattr("modules.reader_job.running", lambda name: True)
        monkeypatch.setattr("modules.reader_job.request_run",
                            lambda reader, by, **kw: asked.append(reader.name) or
                            {"started": True, "run": "x"})
        r = tab["client"].post(f"{BASE}/verify", data={"list": LIST})
        assert r.status_code == 200 and "Reading the controllers now" in r.get_data(as_text=True)
        assert asked == ["sdn-controllers"] and tab["opened"] == []


class TestConfigureIsAJob:
    """C3082: Configure from NetBox…'s preview reads each switch and its confirm writes to each
    switch in turn, so each runs as a job: the request answers at once with the card waiting on
    it, the work runs on the job's thread, the card is drawn again from the job's route, and In
    progress lists it with SDN › Switches as its link, which draws the card in place."""

    def _seen(self, monkeypatch):
        import threading

        from modules import sdn_switches_page as P
        calls = []
        for name in ("configure_preview", "configure_apply"):
            real = getattr(P, name)

            def seen(*a, _real=real, _name=name, **kw):
                calls.append((_name, threading.current_thread() is threading.main_thread()))
                return _real(*a, **kw)
            monkeypatch.setattr(P, name, seen)
        return calls

    def _job(self, html):
        return re.search(r'data-of-job="([0-9a-f]{32})"', html).group(1)

    def test_the_preview_and_the_confirm_answer_at_once_and_their_jobs_do_the_work(
            self, tab, monkeypatch):
        from modules.nsot import capture_job

        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        sw = SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        calls = self._seen(monkeypatch)
        c = tab["client"]
        r = c.post(f"{BASE}/configure/preview", data={"list": LIST, "device": "arista-sw1"})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "Planning OpenFlow" in html and "Nothing is sent" in html
        job = self._job(html)
        assert f'hx-get="{BASE}/configure/job/{job}?list={LIST}"' in html
        assert 'hx-trigger="nmas:openflow_configure from:body"' in html
        assert capture_job.wait(job, 30)
        assert calls == [("configure_preview", False)], calls
        f = _fields(c.get(f"{BASE}/configure/job/{job}?list={LIST}").get_data(as_text=True))
        r = c.post(f"{BASE}/configure/confirm", data={"list": LIST, "hash": f["hash"][0],
                                                      "plan": f["plan"]})
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "Configuring OpenFlow" in html, html[:400]
        run = self._job(html)
        assert capture_job.wait(run, 30)
        assert calls[1:] == [("configure_apply", False)], calls
        assert len(sw.sets) == 1, "the job configured the switch once"
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == run]
        assert row["page"] == f"/v2/sdn/switches?list={LIST}&config_job={run}"

    def test_a_running_card_carries_only_what_its_page_draws(self, tab):
        """C4583: the running card carried the job's seconds, which its template never reads;
        tests/test_v2_context_is_drawn.py saw it only when the job outlived the request. Held
        here at running, for both jobs, with no race."""
        from modules import sdn_switches_page as P
        from tests import v2_context as V

        env = tab["client"].application.jinja_env
        read = V.template_reads(env, "v2/_sdn_of_config.html").names
        for kind, state in ((P.APPLY_KIND, "configuring"), ("", "planning")):
            card = P.configure_job_card(LIST, "a" * 32, {
                "state": "running", "kind": kind, "elapsed_s": 3.2,
                "so_far": {"results": [], "left": ["arista-sw1"]}})
            assert card["state_card"] == state and card["left"] == ["arista-sw1"]
            assert set(card) - read == set(), state

    def test_in_progress_s_link_draws_the_card_in_place_and_opens_it(self, tab, monkeypatch):
        from modules import in_flight
        from modules.nsot import capture_job

        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        c = tab["client"]
        job = self._job(c.post(f"{BASE}/configure/preview", data={
            "list": LIST, "device": "arista-sw1"}).get_data(as_text=True))
        assert capture_job.wait(job, 30)
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        viewer = row["actor"]
        assert not in_flight.job_opened(row, viewer), "finished, not opened yet"
        page = unescape(c.get(f"{BASE}?list={LIST}&config_job={job}").get_data(as_text=True))
        assert 'id="of-config-op"' in page and "Configure OpenFlow on 1 switch" in page
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert in_flight.job_opened(row, viewer), "drawn on its page, it is opened"

    def _two(self, tab, monkeypatch, second):
        """Both Aristas confirmed, *second* run in place of the second's apply; the job's card
        while the second runs, the keys announced by then, and the job."""
        from modules import invalidation, op_progress
        from modules.sdn import openflow_config as OC

        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        SwitchConn.at["2001:db8::6"] = Switch("arista-sw2.txt")
        tab["listed"]["dpids"] = [DPIDS["arista-sw1"], DPIDS["arista-sw2"]]
        c, real, said = tab["client"], OC.apply, {}
        f = _fields(_through(c, f"{BASE}/configure/preview", data={
            "list": LIST, "device": ["arista-sw1", "arista-sw2"]}).get_data(as_text=True))
        told, tell = [], invalidation.announce
        monkeypatch.setattr(invalidation, "announce", lambda keys, **kw: told.append(
            tuple(keys)) or tell(keys, **kw))

        def apply(network, device, h, **kw):
            if device == "arista-sw2":
                job = said["job"] = op_progress.current()
                said["told"] = told.count(("openflow_configure", "sdn"))
                said["card"] = unescape(c.get(f"{BASE}/configure/job/{job}?list={LIST}")
                                        .get_data(as_text=True))
                second()
            return real(network, device, h, **kw)
        monkeypatch.setattr(OC, "apply", apply)
        done = _through(c, f"{BASE}/configure/confirm", data={
            "list": LIST, "hash": f["hash"][0], "plan": f["plan"]})
        return said, unescape(done.get_data(as_text=True))

    def test_each_switch_s_result_is_drawn_as_it_lands(self, tab, monkeypatch):
        """C2908: while the second is configured the card already holds the first's row."""
        said, done = self._two(tab, monkeypatch, lambda: None)
        card = said["card"]
        assert "Configuring OpenFlow" in card and "1 of 2 done" in card
        assert re.findall(r'data-switch="([^"]+)"', card) == ["arista-sw1"]
        assert re.search(r'left: <span class="mono">arista-sw2</span>', card), card
        assert said["told"] == 1, "open pages were told when the first landed"
        assert re.findall(r'data-switch="([^"]+)"', done) == ["arista-sw1", "arista-sw2"]
        assert "Configured 2 of 2" in done and "The job stopped" not in done

    def test_a_job_that_stops_part_way_keeps_what_was_configured(self, tab, monkeypatch):
        """It read "Nothing was configured" though the first switch had been."""
        def broken():
            raise RuntimeError("planted")
        _said, done = self._two(tab, monkeypatch, broken)
        assert "Nothing was configured" not in done and "Configured 1 of 2" in done
        assert "The job stopped before its end (RuntimeError: planted)" in done
        assert re.findall(r'data-switch="([^"]+)"', done) == ["arista-sw1"]
        assert 'Not known for <span class="mono">arista-sw2</span>' in done

    def _rollout(self, monkeypatch, outcome_of, wait_for=None):
        """`configure_apply` of three switches with each apply answered by *outcome_of*
        (device -> outcome); each apply's start and end kept in order. *wait_for* maps a
        device to the one whose apply must have STARTED before it ends (at once, never one
        after another), with a bound."""
        import threading

        from modules import sdn_switches_page as P
        from modules.sdn import openflow_config as OC

        seen, started, jobs = [], {d: threading.Event() for d in ("sw1", "sw2", "sw3")}, {}
        self.jobs = jobs

        from modules import op_progress

        def apply(network, device, h, **kw):
            seen.append(("start", device))
            jobs[device] = op_progress.current()
            started[device].set()
            if wait_for and device in wait_for:
                assert started[wait_for[device]].wait(10), \
                    f"{device} ended before {wait_for[device]} began: one after another"
            seen.append(("end", device))
            return {"outcome": outcome_of(device), "error": ""}
        monkeypatch.setattr(OC, "apply", apply)
        pairs = [("sw1", "1" * 64), ("sw2", "2" * 64), ("sw3", "3" * 64)]
        confirmed = P.batch_hash([{"device": d, "hash": h} for d, h in pairs])
        landed = []
        with op_progress.running_as("job-1"):
            card = P.configure_apply(LIST, pairs, confirmed, actor="a", actor_verified="v",
                                     each=lambda rows: landed.append([r["device"] for r in rows]))
        return card, seen, landed

    def test_c2908_the_first_switch_goes_alone_then_the_rest_at_once(self, monkeypatch):
        card, seen, landed = self._rollout(monkeypatch, lambda d: "verified",
                                           wait_for={"sw2": "sw3", "sw3": "sw2"})
        assert seen[:2] == [("start", "sw1"), ("end", "sw1")], "the first alone, first"
        assert {e for e in seen[2:4]} == {("start", "sw2"), ("start", "sw3")}, seen
        assert [r["device"] for r in card["results"]] == ["sw1", "sw2", "sw3"], \
            "the card in the preview's order"
        assert card["ok"] == 3 and card["level"] == "ok" and card["not_started"] == []
        assert landed[0] == ["sw1"] and len(landed) == 3
        assert self.jobs == {"sw1": "job-1", "sw2": "job-1", "sw3": "job-1"}, \
            "each switch's hold names the job, on whichever thread it ran (C4531)"

    def test_c2908_a_first_switch_that_does_not_verify_starts_no_other(self, monkeypatch):
        card, seen, _landed = self._rollout(
            monkeypatch, lambda d: "rolled back" if d == "sw1" else "verified")
        assert seen == [("start", "sw1"), ("end", "sw1")], seen
        assert card["not_started"] == ["sw2", "sw3"] and card["left"] == []
        assert card["held_back"] == ("the first switch, sw1, did not verify (rolled back), and "
                                     "a rollout keeps one switch first")
        assert card["total"] == 3 and card["ok"] == 0 and card["level"] == "danger"

    def test_c2908_the_card_says_a_switch_never_started_sent_nothing(self, tab, monkeypatch):
        from modules.sdn import openflow_config as OC

        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        SwitchConn.at["2001:db8::6"] = Switch("arista-sw2.txt")
        tab["listed"]["dpids"] = [DPIDS["arista-sw1"], DPIDS["arista-sw2"]]
        c = tab["client"]
        f = _fields(_through(c, f"{BASE}/configure/preview", data={
            "list": LIST, "device": ["arista-sw1", "arista-sw2"]}).get_data(as_text=True))
        asked = []
        monkeypatch.setattr(OC, "apply", lambda network, device, h, **kw: asked.append(
            device) or {"outcome": "rolled back", "error": "planted"})
        done = unescape(_through(c, f"{BASE}/configure/confirm", data={
            "list": LIST, "hash": f["hash"][0], "plan": f["plan"]}).get_data(as_text=True))
        assert asked == ["arista-sw1"], asked
        assert ('Not configured: <span class="mono">arista-sw2</span>, never started and sent '
                "nothing, because the first switch, arista-sw1, did not verify (rolled back)"
                in done), done
        assert "Configured 0 of 2" in done and "Not known for" not in done

    def test_a_confirm_not_bound_to_the_preview_starts_no_job(self, tab, monkeypatch):
        from modules.nsot import capture_job

        before = {j["job"] for j in capture_job.card_jobs()}
        r = tab["client"].post(f"{BASE}/configure/confirm", data={
            "list": LIST, "hash": "0" * 64, "plan": ["arista-sw1=" + "1" * 64]})
        assert r.status_code == 409 and 'data-of-job="' not in r.get_data(as_text=True)
        assert {j["job"] for j in capture_job.card_jobs()} == before

    def test_a_job_this_server_no_longer_holds_says_so(self, tab, monkeypatch):
        """A preview pressed, then its job lost (the server restarted): the card's own
        re-read says there is no record, marks nothing opened and starts nothing."""
        from modules.nsot import capture_job

        _confirm(monkeypatch, "arista-sw1", "arista_eos")
        SwitchConn.at["192.0.2.2"] = Switch("arista-sw1.txt", running="hostname x\n")
        c = tab["client"]
        html = c.post(f"{BASE}/configure/preview",
                      data={"list": LIST, "device": "arista-sw1"}).get_data(as_text=True)
        job = self._job(html)
        assert capture_job.wait(job, 30)
        (again,) = re.findall(r'hx-get="([^"]*/configure/job/[0-9a-f]{32}[^"]*)"', html)
        monkeypatch.setattr(capture_job, "get", lambda j: None)
        for name in ("mark_opened", "start"):
            monkeypatch.setattr(capture_job, name, lambda *a, _n=name, **k: pytest.fail(
                f"capture_job.{_n} called by reading a job this server no longer holds"))
        r = c.get(unescape(again))
        html = r.get_data(as_text=True)
        assert r.status_code == 409
        assert "Nothing was configured" in html and "no record of that job" in html
