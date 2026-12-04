"""Common changes to an interface with no AI (the operator's cost diet, 2026-11-29, C4388;
docs/design/ai-cost-diet.md section 2, items 1 and 2; board interface-actions;
modules/interface_actions.py).

- **The rows:** each interface of the device's committed intent, its IPv4 and IPv6 addresses
  beside each other, Edit description… and Shut or No shut on every row, Access VLAN… on an
  access port only.
- **THE plan a model's change builds:** each action's plan is `plan_engine.CHANGE`'s: one
  ``intent-edit`` whose patch is computed from committed intent, then ``intent-deploy`` of the
  device; previewed by the plan engine, its hash the one the same steps written by a model get,
  drawn by the plan's own card with Approve posting to `plans_v2.approve` (no new route on the
  approval path, no model call).
- **Refused in place,** naming what was compared: an interface intent does not hold, a change
  intent holds already, a VLAN out of range or on a port that is not an access port.
- **The assistant** (item 2): a request that is one of the three, naming a device Mercury holds
  and one of its interfaces, is answered with the form pre-filled, no model call and nothing
  recorded as the manual's gap; anything else goes to the model as before.

The fixtures are the host's committed documents (tests/test_committed_before_p1.py's `host`:
r2, a router, and s1, a switch with access ports); the plan engine's preview runs on them with
tests/test_plan_description_deploy.py's `lab` (the deploy's reach and guards stood in).
"""
import json
import re
from html import unescape

import pytest

from modules import interface_actions as IA
from modules import plan_engine as E
from tests.ai_person import PERSON, pressed_by
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture)
from tests.test_plan_description_deploy import lab  # noqa: F401 (the fixture)

NOW = "P2P to s2 Gi0/2 - RIPng"


def _ref():
    from modules.nsot import listref
    return listref.resolve("Lab")


def _head(repo) -> str:
    """The network's repository's HEAD: a read commits nothing."""
    from tests.test_intent_patch import _git
    return _git(repo, "rev-parse", "HEAD").strip()


class TestTheRows:
    def test_r2s_rows_from_committed_intent_ipv4_beside_ipv6(self, host):  # noqa: F811
        got = IA.rows(_ref(), "r2")
        assert got["state"] == "ok", got
        by = {r["name"]: r for r in got["rows"]}
        assert list(by) == ["Loopback0", "GigabitEthernet1", "GigabitEthernet2",
                            "GigabitEthernet3"]
        g3 = by["GigabitEthernet3"]
        assert (g3["description"], g3["ipv4"], g3["ipv6"]) == (
            NOW, "10.255.2.12 255.255.255.254", ["2001:DB8:2:C::1/64"]), g3
        assert g3["actions"] == ["description", "shut", "no_shut"], (
            "a routed port: no Access VLAN…; neither admin key set: both Shut and No shut")
        assert got["counts"] == {"all": 4, "shut": 0, "access": 0}

    def test_s1s_access_ports_offer_access_vlan_its_trunk_does_not(self, host):  # noqa: F811
        by = {r["name"]: r for r in IA.rows(_ref(), "s1")["rows"]}
        assert by["GigabitEthernet1/0"]["actions"] == ["description", "shut", "no_shut",
                                                       "access_vlan"]
        assert (by["GigabitEthernet1/0"]["mode"], by["GigabitEthernet1/0"]["vlan"]) == (
            "access", "10")
        assert "access_vlan" not in by["GigabitEthernet0/3"]["actions"], "a trunk"
        assert by["GigabitEthernet0/3"]["mode"] == "trunk"

    def test_a_port_intent_shuts_offers_no_shut(self):
        assert IA.offered({"name": "Gi4", "shutdown": True}) == ["description", "no_shut"]
        assert IA.offered({"name": "Gi4", "no_shutdown": True}) == ["description", "shut"]

    def test_a_port_intent_declares_neither_offers_both(self):
        """Neither shutdown nor no_shutdown in intent (the platform's default): Shut and No
        shut are both offered, each saying what it sets (the review of 8c0672f19)."""
        assert IA.offered({"name": "Gi4"}) == ["description", "shut", "no_shut"]
        assert IA.offered({"name": "Gi4", "shutdown": False, "no_shutdown": False}) == [
            "description", "shut", "no_shut"]
        assert "shutdown" in IA.SETS["shut"] and "no shutdown" in IA.SETS["no_shut"]

    def test_the_rows_are_intent_names_own_interfaces(self, host, monkeypatch):  # noqa: F811
        """One reader of an interface's state from intent (`intent_names.interfaces_of`): the
        rows are drawn from it, never re-derived (the review of 8c0672f19)."""
        from modules.ai import intent_names
        real, seen = intent_names.interfaces_of, []

        def spy(doc):
            seen.append(doc.get("hostname"))
            return real(doc)
        monkeypatch.setattr(intent_names, "interfaces_of", spy)
        assert IA.rows(_ref(), "r2")["state"] == "ok"
        assert seen == ["r2"], seen


class TestThePlan:
    def test_a_description_is_the_plan_a_model_s_change_builds(self, lab):  # noqa: F811
        params, why = IA.plan_params(_ref(), "r2", "description", "GigabitEthernet3", "X")
        assert why == "", why
        assert params == {"steps": [
            {"operation": "intent-edit", "params": {"device": "r2", "changes": [
                {"path": "interfaces.GigabitEthernet3.description", "before": NOW,
                 "after": "X"}]}},
            {"operation": "intent-deploy", "params": {"device": "r2"}}]}
        got = E.preview("Lab", E.CHANGE, params)
        assert got["ok"], got["refused"]
        assert [s["kind"] for s in got["steps"]] == ["intent-edit", "intent-deploy"]
        assert " description X" in got["steps"][1]["drawn"]["program"]
        # The same steps as a model writes them (a dotted path, as the assistant's schema
        # carries it) preview to the same hash: one plan, whoever named it.
        model = E.preview("Lab", E.CHANGE, {"steps": [
            {"operation": "intent-edit", "params": {"device": "r2", "changes": [
                {"path": "interfaces.GigabitEthernet3.description", "before": NOW,
                 "after": "X"}]}},
            {"operation": "intent-deploy", "params": {"device": "r2"}}]})
        assert model["ok"] and model["hash"] == got["hash"], (model, got["hash"])

    def test_shut_and_no_shut_set_both_admin_keys(self, host):  # noqa: F811
        shut, why = IA.plan_params(_ref(), "r2", "shut", "Gi3")
        assert why == "", why
        assert shut["steps"][0]["params"]["changes"] == [
            {"path": "interfaces.GigabitEthernet3.shutdown", "before": False,
             "after": True}], "no_shutdown is false already: only what moves"
        up, why = IA.plan_params(_ref(), "r2", "no_shut", "GigabitEthernet3")
        assert up["steps"][0]["params"]["changes"] == [
            {"path": "interfaces.GigabitEthernet3.no_shutdown", "before": False,
             "after": True}], up

    def test_an_access_vlan_on_an_access_port(self, host):  # noqa: F811
        params, why = IA.plan_params(_ref(), "s1", "access_vlan", "Gi1/0", "30")
        assert why == "", why
        assert params["steps"][0]["params"]["changes"] == [
            {"path": "interfaces.GigabitEthernet1/0.switchport_access_vlan",
             "before": "10", "after": "30"}], "kept as intent holds it: text"

    @pytest.mark.parametrize("action,value,op", [
        ("description", "X", "set_description"), ("shut", "", "shutdown"),
        ("no_shut", "", "no_shutdown")])
    def test_the_change_is_intent_patchs_own_op_applied(self, host, monkeypatch,  # noqa: F811
                                                         action, value, op):
        """The change is computed by applying intent's own patch op (`intent_patch.apply`:
        SetDescription, Shutdown, NoShutdown, the both-keys rule its own) and diffing, never
        re-derived here (the review of 8c0672f19)."""
        from modules.nsot import intent_patch
        real, seen = intent_patch.apply, []

        def spy(doc, patch, *a, **k):
            got, _r = intent_patch.parse(patch)
            seen.append([o.op for o in got.operations])
            return real(doc, patch, *a, **k)
        monkeypatch.setattr(intent_patch, "apply", spy)
        params, why = IA.plan_params(_ref(), "r2", action, "GigabitEthernet3", value)
        assert why == "" and params["steps"][0]["operation"] == "intent-edit", why
        assert seen == [[op]], seen

    @pytest.mark.parametrize("device,action,interface,value,said", [
        ("r2", "description", "GigabitEthernet9", "X",
         "GigabitEthernet9 is not an interface r2's committed intent holds (it holds "
         "Loopback0, GigabitEthernet1, GigabitEthernet2, GigabitEthernet3)"),
        ("r2", "description", "GigabitEthernet3", NOW,
         "r2's committed intent already holds this for GigabitEthernet3"),
        ("r2", "description", "GigabitEthernet3", "", "the description is "),
        ("s1", "access_vlan", "GigabitEthernet0/3", "30",
         "GigabitEthernet0/3 is not an access port in s1's committed intent (its mode is "
         "trunk): Access VLAN… is for an access port"),
        ("s1", "access_vlan", "GigabitEthernet1/0", "5000",
         "the VLAN '5000' is not a whole number from 1 to 4094"),
        ("s1", "access_vlan", "GigabitEthernet1/0", "10",
         "s1's committed intent already holds this for GigabitEthernet1/0"),
        ("r2", "reload", "GigabitEthernet3", "", "'reload' is not one of the interface actions"),
    ])
    def test_refused_naming_what_was_compared(self, host, device, action, interface,  # noqa: F811
                                              value, said):
        params, why = IA.plan_params(_ref(), device, action, interface, value)
        assert params is None and why.startswith(said), why


class TestTheScreen:
    def test_the_intent_tab_draws_the_card_and_its_controls(self, host):  # noqa: F811
        before = _head(host["repo"])
        resp = host["client"].get("/v2/device/s1?tab=intent&list=Lab")
        assert resp.status_code == 200, resp.status_code
        html = resp.get_data(as_text=True)
        card = html[html.index("data-ifa-card"):]
        card = card[:card.index("</section>")]
        assert "10 interfaces in s1's committed intent, 2 access ports." in unescape(card)
        rows = dict(re.findall(r'<tbody data-ifa="([^"]+)">(.*?)</tbody>', card, re.S))
        acts = {n: re.findall(r'data-ifa-action="([a-z_]+)"', t) for n, t in rows.items()}
        # The admin state is one switch (Up | Shut) in the Admin column, before the changes
        # (the UX fork's step 8c, board device-config D): neither declared, both sides press.
        assert acts["GigabitEthernet1/0"] == ["no_shut", "shut", "description", "access_vlan"]
        assert acts["GigabitEthernet0/3"] == ["no_shut", "shut", "description"]
        for n, t in rows.items():
            admin = re.search(r'data-ifa-admin="([a-z]+)"', t).group(1)
            pressed = re.findall(r'class="seg-btn on" aria-current="true"[^>]*>([A-Za-z]+)<', t)
            assert pressed == {"up": ["Up"], "shut": ["Shut"]}.get(admin, []), (n, admin, pressed)
        assert 'data-family="ipv4">10.255.1.21 255.255.255.255' in rows["Loopback0"]
        assert 'data-family="ipv6">2001:DB8:1::21/128' in rows["Loopback0"]
        # One (i) beside each action and one beside each row's switch, and the card's own "How
        # does this work?" in words beside its heading (C503: once per card).
        assert card.count('data-manual="plans#interface-actions"') == sum(
            len([a for a in v if a not in ("shut", "no_shut")]) for v in acts.values()) + \
            len(rows) + 1
        assert _head(host["repo"]) == before, "drawing the card commits nothing"

    def test_edit_description_opens_its_form_filled_from_intent(self, host):  # noqa: F811
        before = _head(host["repo"])
        resp = host["client"].get("/v2/device/r2/interfaces/form?list=Lab&interface="
                                  "GigabitEthernet3&do=description",
                                  headers={"HX-Request": "true"})
        html = unescape(resp.get_data(as_text=True))
        assert resp.status_code == 200 and f'value="{NOW}"' in html, html
        assert "/v2/device/r2/interfaces/plan" in html and 'name="do" value="description"' in html
        assert _head(host["repo"]) == before, "opening the form commits nothing"

    def test_the_plan_is_drawn_by_the_plans_own_card_approve_its_own(self, lab):  # noqa: F811
        before = _head(lab["repo"])
        resp = lab["client"].get("/v2/device/r2/interfaces/plan?list=Lab&interface="
                                 "GigabitEthernet3&do=description&value=uplink",
                                 headers={"HX-Request": "true"})
        raw = resp.get_data(as_text=True)
        html = unescape(raw)
        assert resp.status_code == 200, html[:400]
        assert 'id="plan-card-ifa-GigabitEthernet3"' in html
        hidden = unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1))
        params, _w = IA.plan_params(_ref(), "r2", "description", "GigabitEthernet3", "uplink")
        assert json.loads(hidden) == params
        want = E.preview("Lab", E.CHANGE, params)["hash"]
        assert re.search(r'hx-post="/v2/plans/approve\?list=Lab"[^>]*hx-vals=\'\{"hash": "'
                         + want, html), "Approve is the plan card's own, bound to its hash"
        assert _head(lab["repo"]) == before and lab["calls"] == [], \
            "the preview commits nothing and deploys nothing until Approve"

    def test_a_refusal_is_said_in_place_with_the_form_again(self, host):  # noqa: F811
        before = _head(host["repo"])
        resp = host["client"].get("/v2/device/s1/interfaces/plan?list=Lab&interface="
                                  "GigabitEthernet1/0&do=access_vlan&value=5000",
                                  headers={"HX-Request": "true"})
        html = unescape(resp.get_data(as_text=True))
        assert "No plan built:</strong> the VLAN '5000' is not a whole number" in html, html
        assert 'value="5000"' in html, "the form drawn again with what was asked"
        assert _head(host["repo"]) == before, "a refusal commits nothing"

    def test_an_open_form_or_preview_holds_the_cards_redraw(self, lab):  # noqa: F811
        """The card redraws on intent's announcement; a form or a plan under review in a row's
        slot carries `data-holds-live`, so the redraw waits (Show it now) and the typed reason
        survives (the review of 8c0672f19)."""
        before = _head(lab["repo"])
        form = lab["client"].get("/v2/device/r2/interfaces/form?list=Lab&interface="
                                 "GigabitEthernet3&do=description",
                                 headers={"HX-Request": "true"}).get_data(as_text=True)
        assert re.match(r'\s*<div class="ifa-form"[^>]*data-holds-live="review"', form), form
        plan = lab["client"].get("/v2/device/r2/interfaces/plan?list=Lab&interface="
                                 "GigabitEthernet3&do=description&value=uplink",
                                 headers={"HX-Request": "true"}).get_data(as_text=True)
        root = re.match(r"\s*(<[^>]+>)", plan).group(1)
        assert 'data-holds-live="review"' in root, root
        # The held element holds THE plan, bound to the hash intent's change previews to.
        params, _w = IA.plan_params(_ref(), "r2", "description", "GigabitEthernet3", "uplink")
        want = E.preview("Lab", E.CHANGE, params)["hash"]
        held = plan[plan.index('id="plan-card-ifa-GigabitEthernet3"'):]
        assert want in held, "the card under review is the plan's own, inside the held element"
        assert _head(lab["repo"]) == before and lab["calls"] == [], "a held preview ran nothing"

    @pytest.mark.parametrize("args,said", [
        ("do=description&value=" + "x" * 300,
         "the value is 300 characters; an interface action takes at most 240"),
        ("do=description&value=x&interface=" + "G" * 70,
         "the interface is 70 characters; an interface name is at most 64"),
    ])
    def test_a_value_too_long_is_refused_never_cut(self, host, args, said):  # noqa: F811
        if "interface=" not in args:
            args += "&interface=GigabitEthernet3"
        before = _head(host["repo"])
        for route in ("form", "plan"):
            html = unescape(host["client"].get(
                f"/v2/device/r2/interfaces/{route}?list=Lab&{args}",
                headers={"HX-Request": "true"}).get_data(as_text=True))
            assert f"No plan built:</strong> {said}" in html, (route, html[:600])
        long = re.search(r"value=(x{241,})", args)
        if long:
            # Never cut: the plan for the whole value is refused, not one for its first 240.
            params, why = IA.plan_params(_ref(), "r2", "description", "GigabitEthernet3",
                                         long.group(1))
            assert params is None and why == said, why
        assert _head(host["repo"]) == before, "a refusal commits nothing"

    def test_a_port_with_neither_state_draws_shut_and_no_shut(self, lab):  # noqa: F811
        html = unescape(lab["client"].get("/v2/device/r2?tab=intent&list=Lab").get_data(
            as_text=True))
        card = html[html.index("data-ifa-card"):]
        g3 = re.search(r'<tbody data-ifa="GigabitEthernet3">(.*?)</tbody>', card, re.S).group(1)
        assert re.findall(r'data-ifa-action="([a-z_]+)"', g3) == ["no_shut", "shut",
                                                                  "description"]
        assert 'aria-current="true"' not in g3 and "not set" in g3, "neither side pressed"
        assert IA.SETS["shut"] in g3 and IA.SETS["no_shut"] in g3, "each says what it sets"
        # Pressing No shut (its own hx-get) draws the plan that sets no shutdown in intent.
        press = re.search(r'data-ifa-action="no_shut" hx-get="([^"]+)"', g3).group(1)
        raw = lab["client"].get(press + "&list=Lab", headers={"HX-Request": "true"}).get_data(
            as_text=True)
        hidden = json.loads(unescape(re.search(r'name="params" value="([^"]*)"', raw).group(1)))
        params, _w = IA.plan_params(_ref(), "r2", "no_shut", "GigabitEthernet3")
        assert hidden == params, "the press drew THE plan for No shut"
        assert params["steps"][0]["params"]["changes"] == [
            {"path": "interfaces.GigabitEthernet3.no_shutdown", "before": False, "after": True}]

    def test_nothing_new_on_the_approval_path(self):
        """The interface routes are reads: no new route is gated or declared beside the plan
        card's own Approve."""
        from modules import route_gates
        import app as APP
        mine = {r.endpoint for r in APP.app.url_map.iter_rules()
                if r.endpoint.startswith("device_v2.interface")}
        assert mine == {"device_v2.interfaces", "device_v2.interface_form",
                        "device_v2.interface_plan"}
        for rule in APP.app.url_map.iter_rules():
            if rule.endpoint in mine:
                assert rule.methods - {"HEAD", "OPTIONS"} == {"GET"}, rule
                assert rule.endpoint not in route_gates.GATES


# ── the assistant: the form, no model (item 2) ──────────────────────────────────────────────

@pytest.fixture
def asked(host, monkeypatch):  # noqa: F811
    """The assistant's press on r2's page, the model's seam refusing any call."""
    from modules.ai import assistant, gateway

    def never(*a, **k):
        raise AssertionError("no model is asked for a direct action")
    monkeypatch.setattr(gateway, "ask", never)
    monkeypatch.setattr(assistant, "record_gap",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("no gap")))

    def ask(question, device="r2"):
        from modules.ai import triggers
        place = {"screen": "Devices", "network": "Lab", "device": device, "incident": ""}
        with pressed_by(PERSON):
            return assistant.answer(question, screen="Devices", place=place, actor=PERSON,
                                    trigger=triggers.person(PERSON))
    return ask


class TestTheAssistant:
    @pytest.mark.parametrize("question,device,want", [
        ("Change the description of r2 GigabitEthernet3 to X and deploy it", "r2",
         ("description", "r2", "GigabitEthernet3", "X")),
        ("set the description on Gi3 to \"uplink to s2\"", "r2",
         ("description", "r2", "GigabitEthernet3", "uplink to s2")),
        ("shut Gi3 on r2", "r2", ("shut", "r2", "GigabitEthernet3", "")),
        ("Shut down GigabitEthernet1/1 on s1", "r2", ("shut", "s1", "GigabitEthernet1/1", "")),
        ("put Gi1/0 in VLAN 20", "s1", ("access_vlan", "s1", "GigabitEthernet1/0", "20")),
    ])
    def test_one_of_the_three_opens_its_form_with_no_model_call(self, asked, question, device,
                                                                 want):
        from modules.ai import assistant_turns
        got = asked(question, device)
        assert got["state"] == "direct" and got["gap"] is False, got
        d = got["direct"]
        assert (d["action"], d["device"], d["interface"], d["value"]) == want, d
        assert got["calls"] == [] and got["cost_usd"] == 0.0
        assistant_turns.record_outcome(got, question, "Devices", {"network": "Lab"}, PERSON)

    @pytest.mark.parametrize("question", [
        "put Gi0/3 in VLAN 20",                  # s1's trunk: not an access port
        "shut Gi9",                              # an interface r2's intent does not hold
        "Why is Gi3 down?",                      # not one of the three
        "Change the description of r9 Gi3 to X",  # r9 is no device of Lab: never r2's form
        "shut Gi3 and Gi2 on r2",                # two interfaces: not one form
    ])
    def test_anything_else_is_the_models(self, host, question):  # noqa: F811
        from modules.ai import assistant
        device = "s1" if "Gi0/3" in question else "r2"
        place = {"screen": "Devices", "network": "Lab", "device": device, "incident": ""}
        assert assistant.direct_answer(question, place) == {}

    def test_the_interface_is_resolved_by_the_assistants_one_resolver(self, host,  # noqa: F811
                                                                        monkeypatch):
        """Which interface a question names has one home (`assistant.named_interface`, the
        pre-gathered stanza's too): the direct form resolves through it (the review of
        8c0672f19)."""
        from modules.ai import assistant
        real, seen = assistant.named_interface, []

        def spy(question, devices, network):
            seen.append(list(devices))
            return real(question, devices, network)
        monkeypatch.setattr(assistant, "named_interface", spy)
        place = {"screen": "Devices", "network": "Lab", "device": "r2", "incident": ""}
        got = assistant.direct_answer("shut Gi3 on r2", place)
        assert got["direct"]["interface"] == "GigabitEthernet3", got
        assert seen == [["r2"]], seen

    def test_the_evaluation_path_still_asks_the_model(self, host):  # noqa: F811
        """`prepare` is the path a press and an evaluation share: a case worded as one of the
        three still reaches the model's request there; only a person's press (`answer`) is
        answered by the form (the review of 8c0672f19)."""
        from modules.ai import assistant
        place = {"screen": "Devices", "network": "Lab", "device": "r2", "incident": "",
                 "devices": ["r2"]}
        prep = assistant.prepare("shut Gi3 on r2", screen="Devices", place=place)
        assert "done" not in prep and prep["request"]["prompt"], prep.get("done")

    def test_the_answer_draws_the_form_pre_filled(self, asked):
        import app as APP
        from flask import render_template
        got = asked("Change the description of r2 GigabitEthernet3 to uplink and deploy it")
        with APP.app.test_request_context("/"):
            html = unescape(render_template("v2/_assistant_answer.html", got=got))
        assert "Mercury does this without AI:" in html and 'value="uplink"' in html, html
        assert got["direct"]["card"] in html, "its own card id, so its Approve is its own"
        assert "History" not in html and "Was this right" not in html, "no call was made"


FIELD = re.compile(r'<input class="intent-field[^"]*"[^>]*data-path="([^"]*)" '
                   r'data-before="([^"]*)"[^>]*value="([^"]*)"')


class TestTheChangesTray:
    """The Configuration tab's changes tray (the UX fork's step 8c, board device-config E):
    GET /v2/device/<name>/intent/changes previews THE plan an interface change previews
    (`interface_actions.change_plan`), here on the host's committed r2, whose intent passes the
    editor's check (the capture lab's r2 has no syslog heartbeat, so every plan on it is
    refused at its preview)."""

    def _first_text_field(self, lab):  # noqa: F811
        html = lab["client"].get("/v2/device/r2/intent?sec=interfaces&list=Lab").get_data(
            as_text=True)
        for path, before, _v in FIELD.findall(html):
            path, before = json.loads(unescape(path)), json.loads(unescape(before))
            if isinstance(before, str) and path[-1] == "description":
                return path, before
        raise AssertionError("r2's Interfaces section drew no description field")

    def test_the_tray_previews_the_plan_an_interface_change_previews(self, lab):  # noqa: F811
        before_head = _head(lab["repo"])
        path, before = self._first_text_field(lab)
        asked = json.dumps([{"path": path, "before": before, "after": before + " (moved)"}])
        raw = lab["client"].get("/v2/device/r2/intent/changes",
                                query_string={"list": "Lab", "changes": asked},
                                headers={"HX-Request": "true"}).get_data(as_text=True)
        assert 'id="plan-card-intent-tray"' in raw and "data-holds-live" in raw, raw[:400]
        drawn = re.search(r'name="params" value="([^"]*)"', raw)
        assert drawn, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw))[:1500]
        hidden = json.loads(unescape(drawn.group(1)))
        assert hidden == IA.change_plan("r2", [{"path": IA.said_path(path), "before": before,
                                                "after": before + " (moved)"}])
        assert _head(lab["repo"]) == before_head, "a preview commits nothing"

    def test_a_refusal_is_said_in_place_naming_what_it_compared(self, lab):  # noqa: F811
        from modules import intent_sections
        asked = json.dumps([{"path": ["interfaces", "GigabitEthernet1", "mtu"], "before": 1500,
                             "after": "big"}])
        before_head = _head(lab["repo"])
        raw = unescape(lab["client"].get("/v2/device/r2/intent/changes",
                                         query_string={"list": "Lab", "changes": asked},
                                         headers={"HX-Request": "true"}).get_data(as_text=True))
        _none, why = intent_sections.tray_plan("r2", asked)
        assert why == ("interfaces › GigabitEthernet1 › mtu takes a whole number, and “big” is "
                       "not one")
        assert f"No plan built:</strong> {why}." in raw, raw[:600]
        assert "plan-card-intent-tray" not in raw and "data-holds-live" not in raw
        assert _head(lab["repo"]) == before_head, "a refusal commits nothing"
