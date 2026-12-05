"""The UX fork's step 8, slice 8a (C4452; board device-config): a device's committed intent
drawn as sections, a list beside the chosen section, the YAML one press away
(`modules/intent_sections.py`, the Configuration tab's `_intent.html`).

The shapes are read from a document of the parser's own top-level keys (base.py's `parse`),
with an IPv6 address beside an IPv4 one; the page from the capture tests' lab, whose intent
is r2's real capture extracted and committed."""

import json
import re

import pytest

from modules import intent_sections as IS
from tests.test_device_capture_v2 import lab, live_browser, served  # noqa: F401

DOC = """hostname: edge2
platform: cisco_iosxe
interfaces:
- description: management
  ipv4: 192.0.2.12/24
  name: GigabitEthernet1
  shutdown: false
  acls: []
- name: GigabitEthernet2
  ipv6: 2001:db8::2/64
  shutdown: true
  helpers: [192.0.2.1, 192.0.2.2]
  acls: []
vlans: []
routing:
  ospf:
    process_id: 1
    networks:
    - {prefix: 192.0.2.0/24, area: 0}
  bgp:
    asn: 65002
ntp_servers:
- 192.0.2.123
- 2001:db8::123
"""


def _rows(sec):
    return [(r["path"], r["value"]) for r in sec["entries"]]


def _cells(sec):
    return [[c["text"] for c in e["cells"]] for e in sec["entries"]]


def _fields(sec):
    """Each field of *sec* as ``(path, before, kind)``, decoded."""
    out = []
    for e in sec["entries"]:
        for c in (e.get("cells") or [e]):
            if c.get("edit"):
                out.append((json.loads(c["edit"]["path"]), json.loads(c["edit"]["before"]),
                            c["edit"]["kind"]))
    return out


class TestTheShapes:
    def test_the_device_s_values_first_then_each_section_in_order_the_empty_last(self):
        found = IS.sections(DOC)
        assert found["error"] == ""
        assert [s["key"] for s in found["parts"]] == [
            "device", "interfaces", "routing", "ntp_servers", "vlans"]
        assert [s["label"] for s in found["parts"]] == [
            "Device", "Interfaces", "Routing", "Ntp servers", "Vlans"]
        device = found["parts"][0]
        assert _rows(device) == [("hostname", "edge2"), ("platform", "cisco_iosxe")]

    def test_a_list_of_entries_is_a_table_name_first_then_the_order_first_seen(self):
        """A stored document's keys are sorted (the first entry's `description` before its
        `name`); `name` leads, and `acls`, empty in every row, is left out."""
        s = IS.chosen(IS.sections(DOC), "interfaces")
        assert s["kind"] == "table" and s["count"] == 2
        assert s["columns"] == ["name", "description", "ipv4", "shutdown", "ipv6", "helpers"]
        assert _cells(s)[0] == ["GigabitEthernet1", "management", "192.0.2.12/24", "no", "",
                                ""]
        assert _cells(s)[1] == ["GigabitEthernet2", "", "", "yes", "2001:db8::2/64",
                                "192.0.2.1, 192.0.2.2"]

    def test_a_mapping_is_flattened_and_a_nested_value_says_what_it_holds(self):
        s = IS.chosen(IS.sections(DOC), "routing")
        assert s["kind"] == "rows" and s["count"] == 2
        assert _rows(s) == [("ospf.process_id", "1"), ("ospf.networks", "1 item"),
                            ("bgp.asn", "65002")]

    def test_a_list_of_values_is_a_row_each_ipv4_and_ipv6(self):
        s = IS.chosen(IS.sections(DOC), "ntp_servers")
        assert s["kind"] == "items" and s["entries"] == ["192.0.2.123", "2001:db8::123"]

    def test_an_empty_section_is_said_empty(self):
        s = IS.chosen(IS.sections(DOC), "vlans")
        assert s["empty"] and s["count"] == 0

    def test_a_document_that_does_not_parse_or_is_not_a_mapping_has_no_sections(self):
        bad = IS.sections("hostname: s4\ninterfaces: [\n  bad\n")
        assert bad["parts"] == [] and bad["error"].startswith(
            "the document does not parse as YAML at line ")
        listed = IS.sections("- just\n- a list\n")
        assert listed == {"parts": [], "error": "the document is not a mapping of sections"}

    def test_an_unknown_section_chooses_the_first_and_none_chooses_nothing(self):
        assert IS.chosen(IS.sections(DOC), "nope")["key"] == "device"
        assert IS.chosen({"parts": [], "error": ""}, "device") == {}


# ------------------------------------------------ pressed in a real browser, where Firefox runs

SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"
SHOWN = ("return {sec: (document.querySelector('[data-sec-shown]') || {}).dataset,"
         " head: (document.querySelector('.intent-sec-h') || {}).textContent,"
         " on: Array.from(document.querySelectorAll('.intent-sec-link.on'))"
         ".map(a => a.dataset.sec), yaml: !!document.querySelector('#intent .intent-doc'),"
         " search: location.search}")


class TestInARealBrowser:
    def test_a_section_pressed_draws_its_table_and_yaml_draws_the_document(self, served):
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(srv.url("/v2/device/r2?tab=intent"))
        b.wait_for("return !!document.querySelector('[data-intent-sections]') && "
                   f"!!window.NMAS && {SETTLED}", 15)
        at = b.js(SHOWN)
        assert at["on"] == ["device"] and at["head"] == "Device" and not at["yaml"], at
        b.click('.intent-sec-link[data-sec="interfaces"]')
        b.wait_for("var s = document.querySelector('[data-sec-shown]');"
                   f"return s && s.dataset.secShown === 'interfaces' && {SETTLED}", 10)
        at = b.js(SHOWN)
        assert at["on"] == ["interfaces"] and at["head"] == "Interfaces", at
        assert "sec=interfaces" in at["search"], at
        names = b.js("return Array.from(document.querySelectorAll("
                     "'.intent-sec-table tbody tr td:first-child')).map(td => td.textContent)")
        assert names and all(re.match(r"^(GigabitEthernet|Loopback)\d", n) for n in names), names
        b.click('[data-intent-views] a.tab:not(.on)')
        b.wait_for(f"return !!document.querySelector('#intent .intent-doc') && {SETTLED}", 10)
        at = b.js(SHOWN)
        assert at["yaml"] and "view=yaml" in at["search"], at
        text = b.js("return document.querySelector('#intent .intent-doc').textContent")
        assert "hostname: r2" in text and "interfaces:" in text

    #: The section list's box, what it holds, and whether the chosen link is inside its view.
    LIST = ("var l = document.querySelector('.intent-sec-list'), r = l.getBoundingClientRect(),"
            " on = l.querySelector('.intent-sec-link.on'), o = on.getBoundingClientRect();"
            " return {height: Math.round(r.height), scroll: l.scrollHeight, links:"
            " l.querySelectorAll('.intent-sec-link').length, on: on.dataset.sec,"
            " visible: o.top >= r.top - 1 && o.bottom <= r.bottom + 1,"
            " last: Array.from(l.querySelectorAll('.intent-sec-link:not(.is-empty)')).pop()"
            ".dataset.sec}")

    def test_a_long_section_list_scrolls_in_its_column_and_keeps_the_chosen_in_view(
            self, served):
        """C4456: r2's intent has 41 sections, and the list drew all of them, 1,250 px, beside
        a chosen section of 280: the tab 883 px taller than main's. The list is at most 560 px
        and scrolls in its own column; a section chosen far down it draws in the list's view
        after the region redraws (the redraw put the list back at its top)."""
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(srv.url("/v2/device/r2?tab=intent"))
        b.wait_for("return !!document.querySelector('[data-intent-sections]') && "
                   f"!!window.NMAS && {SETTLED}", 15)
        at = b.js(self.LIST)
        assert at["links"] > 20, at                     # a list long enough to need it
        assert at["height"] <= 560 and at["scroll"] > at["height"], at
        far = at["last"]
        b.click(f'.intent-sec-link[data-sec="{far}"]')
        b.wait_for("var s = document.querySelector('[data-sec-shown]');"
                   f"return s && s.dataset.secShown === {far!r} && {SETTLED}", 10)
        at = b.js(self.LIST)
        assert at["on"] == far and at["visible"], at


# --------------------------------------- slice 8c: fields and the changes tray (board E)

EDITABLE = """hostname: edge2
interfaces:
- name: GigabitEthernet2
  description: uplink to core1
  mtu: 1500
  shutdown: false
  ipv6: [2001:db8::2/64]
- name: GigabitEthernet0/1.100
  description: <redacted:secret>
snmp:
  location: rack 4
  settings:
    contact: noc
    community: <redacted:snmp>
ntp_servers: [192.0.2.123, 2001:db8::123]
"""


class TestTheFields:
    def test_each_plain_value_is_a_field_at_the_path_bulk_intent_addresses(self):
        found = IS.sections(EDITABLE)
        assert _fields(IS.chosen(found, "device")) == [], "its name is its identity: drawn"
        ifs = _fields(IS.chosen(found, "interfaces"))
        # A list's item by its name; text, a whole number and true or false each its kind.
        assert (["interfaces", "GigabitEthernet2", "description"], "uplink to core1",
                "text") in ifs
        assert (["interfaces", "GigabitEthernet2", "mtu"], 1500, "number") in ifs
        assert (["interfaces", "GigabitEthernet2", "shutdown"], False, "bool") in ifs

    def test_a_name_a_masked_value_a_list_and_an_unknown_path_are_never_fields(self):
        found = IS.sections(EDITABLE)
        paths = [f[0] for f in _fields(IS.chosen(found, "interfaces"))]
        assert not any(p[-1] == "name" for p in paths), "an item's identifying key is drawn"
        assert ["interfaces", "GigabitEthernet0/1.100", "description"] not in paths, (
            "a value the mask changed is drawn, never a field the mask could be written from")
        assert ["interfaces", "GigabitEthernet2", "ipv6"] not in paths, "a list is drawn"
        snmp = _fields(IS.chosen(found, "snmp"))
        # snmp.location is no path intent's schema knows (`bulk_intent.unknown_paths`): drawn.
        assert [f[0] for f in snmp] == [["snmp", "settings", "contact"]], snmp
        assert IS.chosen(found, "ntp_servers")["kind"] == "items", "items have no path"


class TestTheTrayPlan:
    def _ask(self, *changes):
        return json.dumps([{"path": p, "before": b, "after": a} for p, b, a in changes])

    def test_the_tray_is_the_plan_an_interface_action_makes(self):
        from modules import interface_actions as IA
        params, why = IS.tray_plan("edge2", self._ask(
            (["interfaces", "GigabitEthernet2", "description"], "uplink to core1",
             "  uplink to core2 "),
            (["interfaces", "GigabitEthernet2", "mtu"], 1500, "9000"),
            (["interfaces", "GigabitEthernet2", "shutdown"], False, "true")))
        assert why == "" and params == IA.change_plan("edge2", [
            {"path": "interfaces.GigabitEthernet2.description", "before": "uplink to core1",
             "after": "uplink to core2"},
            {"path": "interfaces.GigabitEthernet2.mtu", "before": 1500, "after": 9000},
            {"path": "interfaces.GigabitEthernet2.shutdown", "before": False, "after": True}])
        # A name holding a dot keeps its path a list, as an interface action writes it.
        dotted, _w = IS.tray_plan("edge2", self._ask(
            (["interfaces", "Gi0/1.100", "description"], "a", "b")))
        assert dotted["steps"][0]["params"]["changes"][0]["path"] == [
            "interfaces", "Gi0/1.100", "description"]

    def test_a_value_set_back_is_left_out_and_a_tray_of_none_is_refused(self):
        params, why = IS.tray_plan("edge2", self._ask(
            (["hostname"], "edge2", "edge2"), (["snmp", "location"], "rack 4", "rack 5")))
        assert why == "" and params["steps"][0]["params"]["changes"] == [
            {"path": "snmp.location", "before": "rack 4", "after": "rack 5"}]
        assert IS.tray_plan("edge2", self._ask((["hostname"], "edge2", "edge2"))) == (
            None, "every change in the tray sets the value intent holds already")

    def test_each_refusal_names_what_it_compared(self):
        assert IS.tray_plan("edge2", self._ask(
            (["interfaces", "Gi2", "mtu"], 1500, "big"))) == (
            None, "interfaces › Gi2 › mtu takes a whole number, and “big” is not one")
        assert IS.tray_plan("edge2", self._ask(
            (["interfaces", "Gi2", "shutdown"], False, "maybe"))) == (
            None, "interfaces › Gi2 › shutdown takes true or false, not “maybe”")
        assert IS.tray_plan("edge2", "[") == (None, "the tray's changes do not parse as JSON")
        assert IS.tray_plan("edge2", "[]") == (None, "the tray holds no change")
        assert IS.tray_plan("edge2", json.dumps([{"path": "hostname", "before": "a",
                                                    "after": "b"}])) == (
            None, "the tray's change 1 has no path of names")
        many = self._ask(*[(["snmp", f"k{i}"], "a", "b") for i in range(33)])
        assert IS.tray_plan("edge2", many) == (
            None, "the tray holds 33 changes, past the 32 one plan's intent change holds")


TRAY = ("var t = document.querySelector('[data-intent-tray]');"
        "return t && {hidden: t.hidden, count: t.querySelector('[data-tray-count]').textContent,"
        " changes: JSON.parse(t.querySelector('[data-tray-changes]').value || '[]')}")


class TestTheTrayInARealBrowser:
    def test_an_edit_survives_another_section_and_previews_its_plan(self, served):
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
        b.go(srv.url("/v2/device/r2?tab=intent&sec=interfaces"))
        b.wait_for("return !!document.querySelector('[data-intent-field]') && "
                   f"!!window.NMAS && {SETTLED}", 15)
        assert b.js(TRAY)["hidden"], "an empty tray is not drawn"
        sel = ('[data-intent-field][data-path*="description"]')
        path = json.loads(b.js(f"return document.querySelector('{sel}').dataset.path"))
        before = json.loads(b.js(f"return document.querySelector('{sel}').dataset.before"))
        b.type(sel, " x")
        tray = b.js(TRAY)
        assert not tray["hidden"] and tray["count"] == "1 change", tray
        assert tray["changes"] == [{"path": path, "before": before, "after": before + " x"}]
        # Another section draws the tab again; the edit is kept, and drawn again on its field.
        b.click('.intent-sec-link[data-sec="device"]')
        b.wait_for("var s = document.querySelector('[data-sec-shown]');"
                   f"return s && s.dataset.secShown === 'device' && {SETTLED}", 10)
        assert b.js(TRAY)["count"] == "1 change"
        # The tray stays at the window's foot over the page; the link is scrolled up first.
        b.js("document.querySelector('.intent-sec-link[data-sec=\"interfaces\"]')"
             ".scrollIntoView({block: 'center'})")
        b.click('.intent-sec-link[data-sec="interfaces"]')
        b.wait_for("var s = document.querySelector('[data-sec-shown]');"
                   f"return s && s.dataset.secShown === 'interfaces' && {SETTLED}", 10)
        assert b.js(f"var f = document.querySelector('{sel}');"
                    "return [f.value, f.classList.contains('is-changed')]") == [before + " x",
                                                                                 True]
        b.click('[data-intent-tray] button[data-op="plans"]')
        b.wait_for(f"return !!document.querySelector('#plan-card-intent-tray') && {SETTLED}", 15)
        # The plan's own card under the tray: its step 1 the intent change. This lab's r2 has
        # no syslog heartbeat, so the editor's check refuses it at the preview, and the card
        # says so; tests/test_interface_actions.py's TestTheChangesTray holds the plan drawn.
        card = b.js("return document.querySelector('#plan-card-intent-tray').textContent")
        assert "Change intent" in card and "syslog block has no heartbeat" in card, card[:400]
        assert b.js("return !!document.querySelector('#intent-tray-plan [data-holds-live]')")
        b.click('[data-tray-discard]')
        tray = b.js(TRAY)
        assert tray["hidden"] and tray["changes"] == [], tray
        assert b.js(f"return document.querySelector('{sel}').value") == before
        assert not b.js("return !!document.querySelector('#plan-card-intent-tray')")
