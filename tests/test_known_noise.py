"""Known noise (C534; `modules/known_noise.py`): a message a person classified as not a fault on
a platform opens no incident, sends no mail and raises no Needs attention row, and every other
line still does. The operator's word of 2026-12-18: since 2026-12-17 ~23:00 UTC Mercury mailed
"s1/s2: something is wrong, and its configuration matches intent: could not fix" and then
"cleared" again and again; measured from Loki the same day, every critical line from the
switches since 2026-12-17 20:00 UTC was vIOS's ``%LINK-2-INTVULN`` (s1 7, s2 25, all on
GigabitEthernet0/2), each firing "Critical syslog received" (``for 0s``, a 5-minute range) once.

- **The rule's own log query:** read from the captured ruler's "Critical syslog received"
  (tests/fixtures/grafana/ruler.json), so Mercury reads the very lines that fired it; a rule
  that names no device from the line has none.
- **The reader keeps each firing line alert's messages** (in its job, never on a page): the
  platform the device names in its sysDescr, and each line's mnemonic and interface, from a
  real line as Loki holds it (masked; the host's, 2026-12-18). Nothing is read while none
  fires.
- **The judgement:** all lines classified on the platform and interface, or nothing withheld:
  one other message, another interface, a cut or unreadable read, no platform, no lines.
- **The heal step:** a known-noise firing opens no incident and reopens none; a firing with a
  line it does not cover opens one; withdrawn, the message opens incidents again.
- **Needs attention:** a known-noise firing is no row; it is said under What was checked.
- **Known noise…:** drawn on the incident; Record by a verified person with a reason keeps the
  classification in the acknowledgement record (drawn in History, withdrawn there); refused,
  naming why, for a message the incident does not offer, a short reason, or no person.
"""
import json
import os
import re
from html import unescape

import pytest

from tests.test_heal_policy import T0, iso
from tests.test_heal_triggers import _Lazy, alert, stored
from tests.test_heal_triggers import world  # noqa: F401  (the fixture)
from tests.test_sdn_connections import networks  # noqa: F401  (the fixture `world` builds on)

T = _Lazy("triggers")
FIX = os.path.join(os.path.dirname(__file__), "fixtures", "grafana")
#: Two of s2's lines as Loki held them on 2026-12-18, masked (read through
#: `device_logs.ask_lines` on the NMAS host; no address in them).
INTVULN = ('Dec 18 14:16:31 s2 6087: s2: *Dec 15 14:41:39.758 UTC: %LINK-2-INTVULN: In critical '
           'region with interrupt level=0, intfc=GigabitEthernet0/2 -Process= "IP Input", '
           'ipl= 0, pid= 129')
INTVULN_SNMP = ('Dec 18 12:46:05 s2 6070: s2: *Dec 15 13:24:58.884 UTC: %LINK-2-INTVULN: In '
                'critical region with interrupt level=0, intfc=GigabitEthernet0/2 -Process= '
                '"IP SNMP", ipl= 0, pid= 303')
#: The same line, its interface edited: a shift the classification must not cover.
INTVULN_GI3 = INTVULN.replace("GigabitEthernet0/2", "GigabitEthernet0/3")
#: Another critical message on the same device (the shape of r2's, measured 2026-10-02 in C534).
OTHER = INTVULN.replace("%LINK-2-INTVULN: In critical region with interrupt level=0, "
                        "intfc=GigabitEthernet0/2 -Process= \"IP Input\", ipl= 0, pid= 129",
                        "%SYS-2-MALLOCFAIL: Memory allocation of 65536 bytes failed")
WHY = "a vIOS emulation message, the switch forwards normally"


def KN():
    import importlib

    return importlib.import_module("modules.known_noise")


def _syslog_rule():
    with open(os.path.join(FIX, "ruler.json"), encoding="utf-8") as fh:
        ruler = json.load(fh)
    for groups in ruler.values():
        for g in groups:
            for r in g["rules"]:
                if r["grafana_alert"]["title"] == "Critical syslog received":
                    return r
    raise KeyError("Critical syslog received")


def _exprs(r):
    return [(d.get("model") or {}).get("expr", "") for d in r["grafana_alert"]["data"]]


def held(*lines, host="s2", platform="vios_l2", **kw):
    """An alert's lines as the reader keeps them, read from *lines* by the real parse."""
    msgs = [dict({k: v for k, v in KN().message_of(ln, host).items() if k != "text"},
                 at=iso(T0 - 30)) for ln in lines]
    return dict({"host": host, "platform": platform, "messages": msgs, "error": "",
                 "cut": False}, **kw)


def classify(network="Default", platform="vios_l2", mnemonic="LINK-2-INTVULN",
             interfaces=("GigabitEthernet0/2",)):
    return KN().record(network, "s2", platform, mnemonic, list(interfaces), why=WHY,
                       by="op@example.invalid", verified="the access proxy's assertion")


# ── The rule's own log query ────────────────────────────────────────────────────────────────

class TestTheRulesLogQuery:
    def test_the_captured_syslog_rule_s_log_query_is_its_log_range(self):
        from modules.readers import grafana_alerts as G

        q = G.line_query(_exprs(_syslog_rule()))
        assert q == ('{job=~".*network_syslog"} |~ "%[A-Z0-9_]+-[0-2]-[A-Z0-9_]+" | regexp '
                     '"\\\\d+: (?P<device>[A-Za-z][A-Za-z0-9._-]*): "'), q

    def test_a_rule_naming_no_device_from_the_line_has_none(self):
        from modules.readers import grafana_alerts as G

        assert G.line_query(['sum(count_over_time({job="network_syslog"} |= "NMAS-HEARTBEAT" '
                             '[750s]))', 'up{job="snmp"} == 0', None]) == ""

    def test_the_parsed_value_carries_it_on_the_line_rule_alone(self):
        from tests.test_grafana_reader import parse

        rules = {r["title"]: r for r in parse()["rules"]}
        assert rules["Critical syslog received"]["line_query"].startswith('{job=~".*network_syslog"}')
        assert not [t for t, r in rules.items()
                    if r["line_query"] and t != "Critical syslog received"], rules.keys()


# ── The reader keeps the lines' messages ────────────────────────────────────────────────────

class TestTheReaderKeepsTheMessages:
    def test_a_real_line_is_its_mnemonic_and_interface(self):
        assert {k: v for k, v in KN().message_of(INTVULN, "s2").items() if k != "text"} == {
            "mnemonic": "LINK-2-INTVULN", "interface": "GigabitEthernet0/2"}

    def test_the_messages_are_the_lines_the_rule_s_own_query_reads(self, monkeypatch):
        from modules.readers import platform_facts

        asked = []
        monkeypatch.setattr(platform_facts, "measured", lambda h, known=None: ("vios_l2", "sysDescr"))
        monkeypatch.setattr(KN(), "rule_lines", lambda host, q, since, until: asked.append(
            (host, q, since, until)) or {"error": "", "cut": False, "lines": [
                {"line": INTVULN, "at": iso(T0 - 30)}, {"line": INTVULN_SNMP, "at": iso(T0 - 20)}]})
        rule = {"line_query": "{q}", "query_window_seconds": 600, "interval_seconds": 60}
        got = KN().read_messages("s2", rule, T0 - 60, T0)
        assert asked == [("s2", "{q}", T0 - 60 - 660, T0)], asked
        assert (got["platform"], got["error"], got["cut"]) == ("vios_l2", "", False)
        assert [(m["mnemonic"], m["interface"]) for m in got["messages"]] == [
            ("LINK-2-INTVULN", "GigabitEthernet0/2")] * 2

    def test_the_device_s_lines_by_the_rule_s_label(self, monkeypatch):
        from modules import device_logs
        from modules.integrations.loki import LokiIntegration

        monkeypatch.setattr(LokiIntegration, "is_configured", lambda self: True)
        asked = []
        monkeypatch.setattr(device_logs, "ask_lines", lambda loki, q, s, u, n, direction: asked.append(
            (q, direction)) or {"error": "", "lines": [], "cut": False})
        KN().rule_lines("s2", '{job="x"} | regexp "(?P<device>.)"', 0, 1)
        assert asked == [('{job="x"} | regexp "(?P<device>.)" | device="s2"', "forward")]
        assert KN().rule_lines('s2"} or {', "{q}", 0, 1)["error"], "a name is matched safely"

    def test_only_a_firing_line_alert_of_a_known_device_is_read(self, monkeypatch):
        from modules.readers import grafana_alerts as G
        from modules.readers import platform_facts

        monkeypatch.setattr(platform_facts, "facts", lambda: ({}, "", ""))
        value = {"rules": [{"uid": "u1", "line_query": "{q}"}, {"uid": "u2", "line_query": ""}],
                 "instances": [
                     {"rule_uid": "u1", "kind": "condition", "device": "s2", "active_at": iso(T0)},
                     {"rule_uid": "u1", "kind": "pending", "device": "s1", "active_at": iso(T0)},
                     {"rule_uid": "u1", "kind": "condition", "device": None},
                     {"rule_uid": "u2", "kind": "condition", "device": "r1"}]}
        read = []
        G.line_messages(value, read=lambda h, r, fired, now, known: read.append((h, fired)) or {
            "host": h}, now=T0 + 5)
        assert read == [("s2", T0)], read
        assert [i.get("line_messages") for i in value["instances"]] == [{"host": "s2"}, None,
                                                                         None, None]
        quiet = {"rules": value["rules"], "instances": []}
        G.line_messages(quiet, read=lambda *a: pytest.fail("nothing fires: nothing is read"))


# ── The judgement ───────────────────────────────────────────────────────────────────────────

class TestTheJudgement:
    @pytest.fixture
    def records(self, networks):  # noqa: F811
        """The classification in force, made in the test's own body (red-green: a fixture
        using the module would make its absence a setup error, never a failing test)."""
        def made():
            classify()
            return KN().in_force("Default")["records"]
        return made

    def test_every_line_classified_is_known_noise_and_says_so(self, records):
        got = KN().judge(held(INTVULN, INTVULN_SNMP), records())
        assert got["all"] and got["words"] == (
            "2 lines on s2 classified as known noise on vios_l2: LINK-2-INTVULN"), got

    @pytest.mark.parametrize("case,lines,kw", [
        ("another message beside it", (INTVULN, OTHER), {}),
        ("the message on another interface", (INTVULN_GI3,), {}),
        ("another platform", (INTVULN,), {"platform": "vios"}),
        ("no platform reported", (INTVULN,), {"platform": ""}),
        ("a read cut at its limit", (INTVULN,), {"cut": True}),
        ("a read that failed", (INTVULN,), {"error": "Loki could not be asked: 503"}),
        ("no lines at all", (), {})])
    def test_anything_short_of_every_line_withholds_nothing(self, records, case, lines, kw):
        assert not KN().judge(held(*lines, **kw), records())["all"], case

    def test_no_classification_withholds_nothing(self, networks):  # noqa: F811
        assert not KN().judge(held(INTVULN), {})["all"]

    def test_a_classification_is_its_network_s(self, networks):  # noqa: F811
        classify(network="Branch")
        assert KN().in_force("Default")["records"] == {}
        assert ("vios_l2", "LINK-2-INTVULN") in KN().in_force("Branch")["records"]

    def test_extending_keeps_the_interfaces_it_held(self, networks):  # noqa: F811
        classify()
        classify(interfaces=("GigabitEthernet0/3",))
        entry = KN().in_force("Default")["records"][("vios_l2", "LINK-2-INTVULN")]
        assert KN().interfaces_of(entry) == ["GigabitEthernet0/2", "GigabitEthernet0/3"]
        assert KN().judge(held(INTVULN, INTVULN_GI3), {("vios_l2", "LINK-2-INTVULN"): entry})["all"]

    @pytest.mark.parametrize("kw,said", [
        ({"why": "noise"}, "needs a reason"),
        ({"by": ""}, "verified person"),
        ({"mnemonic": "INTVULN"}, "not a message's mnemonic"),
        ({"platform": 'vios"l2'}, "not one a device names"),
        ({"interfaces": ["GigabitEthernet0/2; reload"]}, "not interfaces")])
    def test_a_record_is_refused_naming_why(self, networks, kw, said):  # noqa: F811
        args = dict(why=WHY, by="op@example.invalid", verified="v", mnemonic="LINK-2-INTVULN",
                    platform="vios_l2", interfaces=["GigabitEthernet0/2"])
        args.update(kw)
        with pytest.raises(KN().Refused, match=said):
            KN().record("Default", "s2", args.pop("platform"), args.pop("mnemonic"),
                        args.pop("interfaces"), **args)
        assert KN().in_force("Default")["records"] == {}


# ── The heal step ───────────────────────────────────────────────────────────────────────────

def _syslog_alert(*lines, device="core-b", **kw):
    return alert(rule="Critical syslog received", device_from="line",
                 labels={"device": device}, device=device,
                 line_messages=held(*[ln.replace("s2", device) for ln in lines], host=device),
                 **kw)


class TestTheHealStep:
    def test_a_known_noise_firing_opens_no_incident(self, world):
        classify()
        got = T.from_alerts("grafana-alerts", {"instances": [_syslog_alert(INTVULN)]}, now=T0)
        assert (got["sighted"], got.get("known_noise")) == (0, 1), got
        assert stored() == []

    def test_a_line_it_does_not_cover_opens_one_carrying_the_lines(self, world):
        classify()
        got = T.from_alerts("grafana-alerts", {"instances": [_syslog_alert(INTVULN, OTHER)]},
                            now=T0)
        assert got["sighted"] == 1
        (inc,) = stored()
        assert [m["mnemonic"] for m in inc["triggers"][0]["line_messages"]["messages"]] == [
            "LINK-2-INTVULN", "SYS-2-MALLOCFAIL"]

    def test_with_nothing_classified_it_opens_as_before(self, world):
        assert T.from_alerts("grafana-alerts", {"instances": [_syslog_alert(INTVULN)]},
                             now=T0)["sighted"] == 1

    def test_judged_again_each_read_so_a_withdrawal_opens_it(self, world):
        from modules import acknowledgements as A

        entry = classify()
        inst = _syslog_alert(INTVULN)
        assert T.from_alerts("grafana-alerts", {"instances": [inst]}, now=T0)["sighted"] == 0
        A.withdraw(entry["row"], entry["event"], entry["at"], why="it was a real fault after all",
                   by="op@example.invalid", verified="v")
        assert T.from_alerts("grafana-alerts", {"instances": [inst]}, now=T0 + 60)["sighted"] == 1


# ── Needs attention ─────────────────────────────────────────────────────────────────────────

class TestNeedsAttention:
    def _source(self, monkeypatch, *lines):
        from modules import attention as A
        from tests.test_grafana_reader import cached

        monkeypatch.setattr(A, "_device_networks", lambda: {"s2": ["Default"]})
        monkeypatch.setattr(A, "_inventory", lambda: (({"s2"}, {}), ""))
        inst = {"rule_uid": "u1", "rule": "Critical syslog received", "kind": "condition",
                "state": "Alerting", "labels": {"device": "s2"}, "device": "s2",
                "device_from": "line", "active_at": iso(T0 - 60), "line_messages": held(*lines)}
        value = {"rules": [{"uid": "u1", "title": "Critical syslog received", "labels": {}}],
                 "instances": [inst], "counts": {"rules": 1, "condition": 1}}
        return A.grafana_source(cached=cached(value, value_at=T0))

    def test_known_noise_is_no_row_and_is_said_under_what_was_checked(self, networks,  # noqa: F811
                                                                       monkeypatch):
        classify()
        got = self._source(monkeypatch, INTVULN)
        assert [r for r in got["rows"] if "Critical syslog" in r["what"]] == [], got["rows"]
        assert ("1 alert(s) of known noise, not raised: Critical syslog received: 1 line on s2 "
                "classified as known noise on vios_l2: LINK-2-INTVULN") in got["checked"]

    def test_unclassified_it_is_a_row_as_before(self, networks, monkeypatch):  # noqa: F811
        classify()
        got = self._source(monkeypatch, INTVULN, OTHER)
        assert [r for r in got["rows"] if "Critical syslog" in r["what"]], got["rows"]
        assert "known noise" not in got["checked"]


# ── Known noise… on the incident ────────────────────────────────────────────────────────────

class TestTheControl:
    @pytest.fixture
    def page(self, world):
        """A client; its incident is planted by the test's own first request (`_iid`), so the
        module's absence fails the test's body, never its setup (red-green)."""
        import app as A

        A.app.config["TESTING"] = True
        c = A.app.test_client()
        c.iid = None
        return c

    @staticmethod
    def _iid(c):
        if c.iid is None:
            T.from_alerts("grafana-alerts",
                          {"instances": [_syslog_alert(INTVULN, INTVULN_SNMP)]}, now=T0)
            (inc,) = stored()
            c.iid = inc["id"]
        return c.iid

    def _html(self, c):
        r = c.get(f"/v2/incident/{self._iid(c)}?list=Default")
        assert r.status_code == 200
        return r.get_data(as_text=True)

    def _post(self, c, **form):
        data = {"platform": "vios_l2", "mnemonic": "LINK-2-INTVULN", "why": WHY}
        data.update(form)
        return c.post(f"/v2/incident/{self._iid(c)}/known-noise?list=Default", data=data,
                      headers={"HX-Request": "true"})

    def test_the_incident_offers_its_message_in_a_modal(self, page):
        html = self._html(page)
        assert "%LINK-2-INTVULN</span> on vios_l2, 2 lines on GigabitEthernet0/2" in html
        assert 'data-modal-open="inc-noise-kn-' in html and "Known noise…" in html
        assert 'name="mnemonic" value="LINK-2-INTVULN"' in html and "<dialog" in html
        # Pressed: Record posts where its button says, with the modal's own fields as drawn
        # (its hx-include) and a reason typed, and the classification is recorded.
        post = re.search(r'hx-post="([^"]+)" hx-include="#(inc-noise-kn-[0-9a-f]+-f)"', html)
        assert post, "Record posts the modal's own fields"
        box = html.split(f'id="{post.group(2)}"', 1)[1].split("</div>", 1)[0]
        drawn = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', box))
        r = page.post(unescape(post.group(1)), data=dict(drawn, why=WHY),
                      headers={"HX-Request": "true"})
        assert r.status_code == 200, r.get_data(as_text=True)
        assert ("vios_l2", "LINK-2-INTVULN") in KN().in_force("Default")["records"]

    def test_record_keeps_it_as_the_person_and_the_incident_says_so(self, page):
        from tests.conftest import TEST_PERSON

        r = self._post(page)
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "Recorded as known noise by you" in body, body
        entry = KN().in_force("Default")["records"][("vios_l2", "LINK-2-INTVULN")]
        assert (entry["by"], entry["why"], KN().interfaces_of(entry)) == (
            TEST_PERSON, WHY, ["GigabitEthernet0/2"])
        assert "Classified as known noise by" in self._html(page)

    @pytest.mark.parametrize("form,said", [
        ({"mnemonic": "SYS-2-MALLOCFAIL"}, "offers no message SYS-2-MALLOCFAIL"),
        ({"platform": "csr1000v"}, "offers no message LINK-2-INTVULN on csr1000v"),
        ({"why": "noise"}, "needs a reason")])
    def test_refused_naming_why_the_reason_kept_and_the_box_open_again(self, page, form, said):
        r = self._post(page, **form)
        body = r.get_data(as_text=True)
        assert r.status_code == 409 and "Not recorded:" in body and said in body, body
        assert KN().in_force("Default")["records"] == {}
        if "why" in form:
            assert "data-modal-reopen" in body and 'value="noise"' in body

    def test_no_person_no_record(self, page, monkeypatch):
        from modules import identity

        monkeypatch.setattr(identity, "verified_identity", lambda *a, **k: None)
        r = self._post(page)
        assert r.status_code == 409 and "verified person" in r.get_data(as_text=True)
        assert KN().in_force("Default")["records"] == {}
