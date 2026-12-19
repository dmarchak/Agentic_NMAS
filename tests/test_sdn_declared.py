"""What a person has declared about a network's hosts to its SDN responses (C2010, C2019, C2262;
modules/sdn/declared.py), no network, a fake clock.

- A host never targeted: AUTO never acts on it, at the decision and again at the send; a person
  sends a response against it only with a typed reason, kept with the response. Devices,
  controllers, this host and the services the settings name are never targeted with nothing
  declared. A list that cannot be read is never empty.
- Expected activity: the detections a declared source raises under the rules named are recorded,
  not classified or proposed, and answered as new once the declaration ends.
"""
import json
import os
import time
from html import unescape

import pytest

from modules import history_sources as H
from modules.sdn import closed_loop as CL
from modules.sdn import connections as C
from modules.sdn import declared as D
from modules.sdn import flow_intent as F
from modules.sdn import loop as LP
from modules.sdn import modes as MD
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_modes_loop import NET, T0, collected, detection, mark_lab, observed
from tests.test_sdn_ops_v2 import _scan, form_fields, lab  # noqa: F401 - lab, the fixture
from tests.test_sdn_snapshots import _ctx

PERSON = "admin@example.com"
WHO = {"actor": PERSON, "actor_verified": "access"}


@pytest.fixture
def net(networks, monkeypatch):  # noqa: F811
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda _p=None: [{"hostname": "edge1", "ip": "192.0.2.11"},
                                         {"hostname": "edge2", "ip": "2001:db8::11"}])
    monkeypatch.setattr(C, "connections", lambda n: {"ok": True, "error": "", "connections": [
        {"name": "lab", "url": "http://192.0.2.50:8080"},
        {"name": "six", "url": "http://[2001:db8::50]:8080"},
        {"name": "named", "url": "http://controller.example.com:8080"}]})
    from modules import list_settings
    real = list_settings.value
    named = {"grafana_url": "http://192.0.2.61:3000", "loki_url": "http://[2001:db8::62]:3100",
             "prometheus_url": "http://127.0.0.1:9090", "netbox_url": "https://netbox.example.com",
             "syslog_host": "192.0.2.63", "ntp_servers": ["192.0.2.64", "2001:db8::65"]}
    monkeypatch.setattr(list_settings, "value",
                        lambda n, key, default=None: named.get(key, real(n, key, default)))
    monkeypatch.setattr("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"])
    mark_lab(NET)
    return NET


def never(address, **kw):
    return D.declare(NET, "never", address, reason="the course's DNS server",
                     **dict(WHO, **{"now": T0, **kw}))


def expected(address="192.0.2.7", rules=("scan",), days=1, owner="the security team", **kw):
    return D.declare(NET, "expected", address, rules=rules, owner=owner, days=days,
                     reason="the weekly scan", **dict(WHO, **{"now": T0, **kw}))


def seen(source="192.0.2.7", key="k1", rule="scan", **kw):
    return dict(detection(key), rule=rule, source=source, words=f"{source} reached 25 ports", **kw)


def hosts(now=None):
    """The hosts declared in force (what the lab's own set-up declares is not one)."""
    return [r for r in D.rows(NET, now)["rows"] if r["kind"] in ("never", "expected")]


def broken():
    with open(D._path(NET), "a", encoding="utf-8") as fh:
        fh.write("not json\n")


class TestADeclarationIsRefused:
    @pytest.mark.parametrize("edit,said", [
        ({"actor": ""}, "verified person"), ({"actor_verified": "none"}, "verified person"),
        ({"reason": "  "}, "reason"), ({"address": "web1"}, "not 'web1'"),
        ({"address": "0.0.0.0/0"}, "every host"), ({"address": "::/0"}, "every host"),
        ({"kind": "maybe"}, "never or expected")])
    def test_naming_what_is_missing(self, net, edit, said):
        args = dict({"kind": "never", "address": "192.0.2.9", "reason": "dns"}, **WHO)
        args.update(edit)
        with pytest.raises(D.DeclaredRefused) as exc:
            D.declare(NET, args.pop("kind"), args.pop("address"), now=T0, **args)
        assert said in str(exc.value)
        assert hosts(T0) == []

    @pytest.mark.parametrize("edit,said", [
        ({"rules": ()}, "none was"), ({"rules": ("scan", "link_down")}, "'link_down'"),
        ({"owner": " "}, "owner"), ({"days": 0}, "at most 90"), ({"days": 91}, "at most 90"),
        ({"days": "nan"}, "at most 90"), ({"days": "soon"}, "at most 90")])
    def test_expected_activity_is_never_open_ended(self, net, edit, said):
        with pytest.raises(D.DeclaredRefused) as exc:
            expected(**edit)
        assert said in str(exc.value)

    def test_the_same_one_twice_names_the_first(self, net):
        never("192.0.2.9")
        with pytest.raises(D.DeclaredRefused, match="already declared"):
            never("192.0.2.9")

    def test_nothing_is_added_to_a_record_that_cannot_be_read(self, net):
        never("192.0.2.9")
        broken()
        with pytest.raises(D.DeclaredRefused, match="cannot be read"):
            never("192.0.2.10")

    def test_the_record_is_owner_only(self, net):
        never("192.0.2.9")
        assert os.stat(D._path(NET)).st_mode & 0o077 == 0


class TestNeverTargeted:
    @pytest.mark.parametrize("declared,source", [
        ("192.0.2.9", "192.0.2.9"), ("192.0.2.0/28", "192.0.2.9"),
        ("2001:db8::9", "2001:db8:0:0::9"), ("2001:db8::/64", "2001:db8::9")])
    def test_a_declared_host_or_prefix_in_either_family(self, net, declared, source):
        assert not D.never_of(NET, source, T0)["never"]
        never(declared)
        got = D.never_of(NET, source, T0)
        assert got["never"] and "the course's DNS server" in got["words"], got

    @pytest.mark.parametrize("source,why", [
        ("192.0.2.11", "edge1's management address"), ("2001:db8::11", "edge2's"),
        ("192.0.2.50", "the controller lab's"), ("2001:db8::50", "the controller six's"),
        ("192.0.2.60", "Mercury's own"), ("192.0.2.61", "Grafana's"), ("2001:db8::62", "Loki's"),
        ("192.0.2.63", "the syslog collector's"), ("192.0.2.64", "an NTP server's"),
        ("2001:db8::65", "an NTP server's")])
    def test_what_the_network_runs_on_with_nothing_declared(self, net, source, why):
        got = D.never_of(NET, source, T0)
        assert got["never"] and why in got["words"], got

    def test_another_host_and_a_mac_address_are_not(self, net):
        never("192.0.2.9")
        assert not D.never_of(NET, "192.0.2.12", T0)["never"]
        assert not D.never_of(NET, "02:00:00:00:00:01", T0)["never"]
        assert "127.0.0.1" not in {r["address"] for r in D.derived(NET)}

    def test_ended_it_is_targeted_again(self, net):
        row = never("192.0.2.9")
        D.end(NET, row["id"], now=T0 + 5, **WHO)
        assert not D.never_of(NET, "192.0.2.9", T0 + 6)["never"]
        with pytest.raises(D.DeclaredRefused, match="no declaration"):
            D.end(NET, row["id"], now=T0 + 7, **WHO)

    @pytest.mark.parametrize("how", ["record", "inventory", "controllers"])
    def test_a_list_that_cannot_be_read_is_never_empty(self, net, monkeypatch, how):
        def raises(*_a, **_k):
            raise OSError("planted")

        if how == "record":
            never("192.0.2.9")
            broken()
        elif how == "inventory":
            monkeypatch.setattr("modules.device.load_saved_devices", raises)
        else:
            monkeypatch.setattr(C, "connections", lambda n: {"ok": False, "error": "planted",
                                                             "connections": []})
        got = D.never_of(NET, "192.0.2.77", T0)
        assert got["never"] and "could not be read" in got["words"], got


class TestExpected:
    def test_every_source_a_detection_names_is_in_it(self, net):
        expected("192.0.2.0/29")
        rows = D.expecting(NET, T0)["rows"]
        assert D.hold_of(rows, seen("192.0.2.7"))["action"] == D.EXPECTED
        assert D.hold_of(rows, dict(seen(None), sources=["192.0.2.6", "192.0.2.7"]))
        assert not D.hold_of(rows, dict(seen(None), sources=["192.0.2.7", "192.0.2.77"]))
        assert not D.hold_of(rows, seen(None)), "a detection naming no source is never expected"
        assert not D.hold_of(rows, seen("02:00:00:00:00:01"))

    @pytest.mark.parametrize("declared,fired,held", [
        ("scan", "scan", True), ("scan", "flood", False), ("flood", "flood", True),
        ("flood", "high_rate", True), ("flood", "unauthorised_flow", False)])
    def test_only_under_the_rules_named(self, net, declared, fired, held):
        expected(rules=(declared,))
        assert bool(D.hold_of(D.expecting(NET, T0)["rows"], seen(rule=fired))) is held

    def test_it_ends_at_its_expiry(self, net):
        expected(days=1)
        assert D.expecting(NET, T0 + D.DAY - 1)["rows"]
        assert D.expecting(NET, T0 + D.DAY)["rows"] == []


class TestTheLoopHoldsWhatIsExpected:
    @staticmethod
    def a_pass(monkeypatch, at, d, fired=True):
        """One pass on detection *d*; what it answered and which detections were classified."""
        asked = []

        def classify(_n, det, _job, **_kw):
            asked.append(det["key"])
            return {"action": "drop_source", "risk": "low", "params": {}, "classification": {},
                    "person": False, "why": "", "refused_call": "", "words": "planted"}

        monkeypatch.setattr(LP, "classify", classify)
        out = LP.run_pass(NET, collect=collected, now=lambda: at,
                          observe=observed(fired=[d["key"]] if fired else [], detections=[d]),
                          driver=lambda n, c: {"ok": False, "error": "unused"})
        assert out["ok"], out["error"]
        return out, asked

    def test_recorded_and_neither_classified_nor_proposed(self, net, monkeypatch):
        row = expected()
        out, asked = self.a_pass(monkeypatch, T0 + 10, seen())
        assert asked == [] and out["proposed"] == []
        assert [m["by"] for m in out["mitigated"]] == [row["id"]]
        said = " ".join(line["words"] for line in out["lines"])
        assert "declared expected by" in said and "the security team" in said
        assert "response" not in next(line["words"] for line in out["lines"]
                                      if "declared expected" in line["words"])
        assert D.held_counts(NET)[row["id"]]["count"] == 1

    @pytest.mark.parametrize("how", ["expired", "ended"])
    def test_still_firing_when_it_ends_it_is_answered_as_new(self, net, monkeypatch, how):
        row = expected(days=0.01)                      # 864 s
        self.a_pass(monkeypatch, T0 + 10, seen())
        out, asked = self.a_pass(monkeypatch, T0 + 20, seen(), fired=False)
        assert asked == [] and out["released"] == [], "held while it is in force"
        if how == "ended":
            D.end(NET, row["id"], now=T0 + 25, **WHO)
        out, asked = self.a_pass(monkeypatch, T0 + (900 if how == "expired" else 30), seen(),
                                 fired=False)
        assert asked == ["k1"] and len(out["proposed"]) == 1

    def test_a_declaration_that_cannot_be_read_expects_nothing(self, net, monkeypatch):
        expected()
        broken()
        out, asked = self.a_pass(monkeypatch, T0 + 10, seen())
        assert asked == ["k1"] and len(out["proposed"]) == 1
        assert "could not be read" in " ".join(line["words"] for line in out["lines"])

    def test_an_expected_flood_s_rate_is_not_watched_either(self, net, monkeypatch):
        expected(rules=("flood",))
        out, _asked = self.a_pass(monkeypatch, T0 + 10, seen(rule="high_rate"))
        assert out["watching"] == [] and LP.watching(NET)["rows"] == []
        out, _asked = self.a_pass(monkeypatch, T0 + 20, seen("192.0.2.8", "k2", "high_rate"))
        assert len(out["watching"]) == 1, "another source's is"


def the_ask(source="192.0.2.9"):
    return {"action": "drop_source", "connection": "lab", "dpid": 1,
            "detection": {"rule": "scan", "source": source},
            "changes": [{"do": "add_flow", "flow": {"match": {"eth_type": 2048,
                                                             "ipv4_src": source}}}]}


class TestAutoNeverActsOnOne:
    @pytest.fixture
    def auto(self, net):
        MD.turn_on(NET, reason="lab 8 run", until=T0 + 3600, allowed_risk="low", now=T0, **WHO)

    def test_at_the_decision(self, net, auto):
        ask = {"detection": seen("192.0.2.9"), "action": "drop_source"}
        assert MD.decide(NET, "low", T0 + 1, **ask)["auto"]
        never("192.0.2.9")
        got = MD.decide(NET, "low", T0 + 1, **ask)
        assert not got["auto"] and "never targeted" in got["words"], got

    def test_and_again_at_the_send(self, net, monkeypatch):
        monkeypatch.setattr(CL, "response_shape_refusal", lambda *_a: "")
        monkeypatch.setattr(CL, "policy_refusal", lambda *_a: "")
        monkeypatch.setattr("modules.sdn.flow_ops.apply", lambda *a, **k: pytest.fail("sent"))
        never("192.0.2.9")
        got = CL.respond_to_threat(NET, None, confirm={"ask": the_ask(), "hash": "h"},
                                   mode="auto", override="typed", **WHO)
        assert got["outcome"] == "refused" and "never targeted" in got["error"], got


class TestAPersonOverridesWithAReason:
    @pytest.fixture
    def sent(self, net, monkeypatch):
        got = []
        monkeypatch.setattr(CL, "response_shape_refusal", lambda *_a: "")
        monkeypatch.setattr(CL, "policy_refusal", lambda *_a: "")
        monkeypatch.setattr("modules.sdn.flow_ops.apply",
                            lambda *a, **k: got.append(k["response"]) or {"outcome": "verified"})
        return got

    def confirm(self, source, override=""):
        return CL.respond_to_threat(NET, None, confirm={"ask": the_ask(source), "hash": "h"},
                                    override=override, **WHO)

    def test_without_one_nothing_is_sent(self, sent):
        never("192.0.2.9")
        got = self.confirm("192.0.2.9", "  ")
        assert got["outcome"] == "refused" and "reason" in got["error"] and sent == []

    def test_with_one_it_is_sent_and_the_reason_kept(self, sent):
        never("192.0.2.9")
        assert self.confirm("192.0.2.9", "it is the attacker today")["outcome"] == "verified"
        kept = sent[0]["never_target"]
        assert kept["reason"] == "it is the attacker today" and "DNS server" in kept["words"]
        assert json.dumps(sent[0])

    def test_another_host_needs_none_and_keeps_none(self, sent):
        assert self.confirm("192.0.2.77", "a stray reason")["outcome"] == "verified"
        assert "never_target" not in sent[0]


class TestOnTheScreen:
    """SDN › Responses' Declared hosts card, and the override on a response's preview."""

    @staticmethod
    def add(lab, **data):
        r = lab["client"].post("/v2/sdn/declared/add", data=dict({"list": NET}, **data))
        return r.status_code, unescape(r.get_data(as_text=True))

    @staticmethod
    def end(lab, did):
        r = lab["client"].post(f"/v2/sdn/declared/{did}/end", data={"list": NET})
        return r.status_code, unescape(r.get_data(as_text=True))

    @staticmethod
    def card(lab):
        html = lab["client"].get(f"/v2/sdn/responses?list={NET}").get_data(as_text=True)
        return unescape(html[html.index('class="card sdn-declared"'):
                             html.index('class="card sdn-loop"')])

    def test_both_kinds_are_declared_and_ended_there(self, lab):  # noqa: F811
        assert "0 never targeted · 0 expected" in self.card(lab)
        code, html = self.add(lab, kind="never", address="192.0.2.9",
                               reason="the course's DNS server")
        assert code == 200 and "1 never targeted · 0 expected" in html, html[:400]
        code, html = self.add(lab, kind="expected", days="2",
                               address="2001:db8::7", rule=["scan", "flood"],
                               owner="the security team", reason="the weekly scan")
        assert code == 200 and "1 never targeted · 1 expected" in html
        drawn = self.card(lab)
        for said in ("192.0.2.9", "the course's DNS server", "2001:db8::7", "Scan and Flood",
                     "owner the security team", "none yet"):
            assert said in drawn, said
        for r in hosts():
            assert r["by"] == "test-person@example.invalid"
            assert self.end(lab, r["id"])[0] == 200
        assert "0 never targeted · 0 expected" in self.card(lab)

    @pytest.mark.parametrize("data,said", [
        ({"kind": "never", "address": "web1", "reason": "dns"}, "not 'web1'"),
        ({"kind": "expected", "address": "192.0.2.7", "reason": "scan", "owner": "security",
          "days": "1"}, "none was")])
    def test_a_refusal_is_said_and_nothing_kept(self, lab, data, said):  # noqa: F811
        code, html = self.add(lab, **data)
        assert code == 409 and said in html and hosts() == []
        code, html = self.end(lab, "dec-none")
        assert code == 409 and "no declaration" in html

    def test_how_much_an_expected_one_has_hidden(self, lab):  # noqa: F811
        expected(now=time.time())
        assert "none yet" in self.card(lab)
        hold = D.hold_of(D.expecting(NET)["rows"], seen())
        for key in ("k1", "k2"):
            LP.mitigated(NET, seen(key=key), hold)
        assert "2 detections, the last" in self.card(lab)
        code, html = self.end(lab, hold["id"])
        assert code == 200 and "0 never targeted · 0 expected" in html
        assert D.expecting(NET)["rows"] == []

    def test_a_record_that_cannot_be_read_is_said(self, lab):  # noqa: F811
        never("192.0.2.9", now=time.time())
        broken()
        assert "AUTO answers nothing, a response you send asks for your reason" in self.card(lab)
        code, html = self.add(lab, kind="never", address="192.0.2.10", reason="dns")
        assert code == 409 and "cannot be read" in html
        with open(D._path(NET), encoding="utf-8") as fh:
            assert "192.0.2.10" not in fh.read(), "nothing was added"

    def test_history_has_each_declaration_and_its_end(self, lab):  # noqa: F811
        row = never("192.0.2.9", now=time.time())
        D.end(NET, row["id"], **WHO)
        rows = [r for r in H.sdn_modes(_ctx())["events"] if "never targeted" in r["what"]]
        assert [(r["what"], r["outcome"]) for r in rows] == [
            ("Host never targeted by SDN responses", "on"),
            ("Host never targeted by SDN responses: ended", "off")]
        assert "192.0.2.9: the course's DNS server" in rows[0]["detail"]
        broken()
        assert "could not be read" in str(H.sdn_modes(_ctx())["errors"])

    def test_a_person_s_override_is_asked_on_the_preview_and_kept(self, lab):  # noqa: F811
        row = LP.propose(NET, _scan("192.0.2.1"), "drop_source", "low", why="HITL")
        preview = f"/v2/sdn/response/{row['id']}/preview"
        html = lab["client"].post(preview, data={"list": NET}).get_data(as_text=True)
        assert "Send 1 request" in html and 'name="override"' not in html, "the control"
        never("192.0.2.1", now=time.time())
        html = lab["client"].post(preview, data={"list": NET}).get_data(as_text=True)
        assert "Never targeted:" in html and 'name="override"' in html
        fields = form_fields(html)
        r = lab["client"].post("/v2/sdn/response/confirm", data=fields)
        html = unescape(r.get_data(as_text=True))
        assert "carries your reason, and none was given" in html
        assert F.operations(NET)["rows"] == [] and len(LP.awaiting(NET)["rows"]) == 1
        r = lab["client"].post("/v2/sdn/response/confirm",
                               data=dict(fields, override="it is the attacker today"))
        assert "Done, verified" in r.get_data(as_text=True)
        (op,) = F.operations(NET)["rows"]
        assert op["response"]["never_target"]["reason"] == "it is the attacker today"
        assert ("sent against a host never targeted, because: it is the attacker today"
                in json.dumps(LP._read(NET, LP.LOG_FILE)["rows"]))
