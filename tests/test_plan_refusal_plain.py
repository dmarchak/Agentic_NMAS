"""C4386 (the operator's walk of 2026-11-29, step 6): a plan card's refusal leads with the reason
and what to do, in a person's words ("Mercury won't do this: Loopback0 carries 10.255.1.11, the
address Mercury reaches r1 on, so shutting it would cut Mercury off from r1. Change the
management path from another route first."), the step's technical words behind Details.

The management-path guard (`blast_radius.management_path_findings`) yields each refusal as its
sentence and its plain lead from the same operands; the plan engine's preview carries the first
refusing step's lead (`plain`), or a lead naming the step; the moved intent patch (Haiku's plan
in step 6) says what it expected and what intent holds. IPv4 beside IPv6.
"""
import pytest

from modules import plan_engine as E
from tests.test_committed_before_p1 import DEVICES, host  # noqa: F401 (the fixture)
from tests.test_deploy_management_path import (  # noqa: F401 (`known`, the fixture)
    CAPTURE, SHUT_LO0, V4, V6, _loopback0_v4, _shut, known)
from modules.nsot import blast_radius


class TestTheGuardsPlainWords:
    @pytest.mark.parametrize("mgmt_ip", [V4, V6])
    def test_a_shut_loopback_says_it_cuts_mercury_off(self, mgmt_ip):
        (f,) = blast_radius.management_path_findings("edge1", mgmt_ip, CAPTURE, SHUT_LO0)
        assert f["plain"] == (
            f"Mercury won't do this: Loopback0 carries {mgmt_ip}, the address Mercury reaches "
            "edge1 on, so shutting it would cut Mercury off from edge1. Change the management "
            "path from another route first")
        assert f["words"] == blast_radius.management_path_refusals(
            "edge1", mgmt_ip, CAPTURE, SHUT_LO0)[0], "one sentence, two readings"

    def test_removing_the_interface_says_removing_it(self):
        (f,) = blast_radius.management_path_findings("edge1", V4, CAPTURE,
                                                     ["no interface Loopback0"])
        assert "so removing it would cut Mercury off from edge1" in f["plain"], f["plain"]

    def test_another_line_names_what_it_sends(self):
        (f,) = blast_radius.management_path_findings(
            "edge1", V4, CAPTURE, ["interface Loopback0", " no ip address", "exit"])
        assert "so sending `no ip address` to it would cut Mercury off" in f["plain"], f

    def test_an_unreadable_address_says_what_to_correct(self):
        (f,) = blast_radius.management_path_findings("edge1", "edge1.example", CAPTURE,
                                                     SHUT_LO0)
        assert f["plain"].startswith("Mercury won't do this: it cannot read the address it "
                                     "reaches edge1 on"), f["plain"]
        assert f["plain"].endswith("Correct edge1's management address in its inventory first")


class TestThePlanLeadsWithThem:
    @pytest.mark.parametrize("ip", ["v4", "2001:db8:1::12"])
    def test_a_loopback0_shutdown_plan_leads_with_the_plain_reason(self, known, monkeypatch,
                                                                    ip):
        ip = _loopback0_v4() if ip == "v4" else ip
        monkeypatch.setitem(DEVICES["r2"], "ip", ip)
        got = E.preview("Lab", E.CHANGE, _shut("Loopback0"))
        assert not got["ok"]
        assert got["plain"] == (
            f"Mercury won't do this: Loopback0 carries {ip}, the address Mercury reaches r2 "
            "on, so shutting it would cut Mercury off from r2. Change the management path "
            "from another route first"), got["plain"]
        assert got["refused"].startswith("step 2 is refused by its own preview: the deploy's "
                                         "plan refuses it: Loopback0 carries r2's"), got

    def test_a_moved_patch_says_what_it_expected_and_what_intent_holds(self, known):
        """Haiku's step 6: the patch expected Loopback0's shutdown absent; intent holds false."""
        got = E.preview("Lab", E.CHANGE, {"steps": [
            {"operation": "intent-edit", "params": {"device": "r2", "changes": [
                {"path": "interfaces.Loopback0.shutdown", "before": {"__absent__": True},
                 "after": True}]}},
            {"operation": "intent-deploy", "params": {"device": "r2"}}]})
        assert not got["ok"]
        assert got["plain"].startswith(
            "Mercury won't do this: the plan was written for r2's intent as it is not "
            "(interfaces.Loopback0.shutdown: the plan expected "), got["plain"]
        assert got["plain"].endswith("Ask again, so the plan is written from r2's intent as it "
                                     "is"), got["plain"]
        assert "the intent patch expects what intent no longer holds" in got["refused"]

    def test_a_step_with_no_plain_words_of_its_own_is_named(self, known):
        got = E.preview("Lab", E.CHANGE, _shut("GigabitEthernet1"))
        assert not got["ok"]
        assert got["plain"] == ("Mercury won't run this plan: step 2 (Deploy intent) is "
                                "refused by its own check. What it compared is under Details")

    def test_a_plan_that_previews_has_none(self, known):
        got = E.preview("Lab", E.CHANGE, _shut("Loopback0"))
        assert got["ok"] and got["plain"] == "", got


def test_the_card_draws_the_reason_first_and_the_detail_behind_details():
    import app as APP
    from flask import render_template
    c = {"card": "plan-card-x", "state": "preview", "list": "Lab", "plan": "change",
         "preview": {"ok": False, "plain": "Mercury won't do this: Loopback0 carries "
                     "192.0.2.12, the address Mercury reaches r2 on",
                     "refused": "step 2 is refused by its own preview: the deploy's plan "
                     "refuses it: Loopback0 carries r2's management address 192.0.2.12"}}
    with APP.app.test_request_context("/v2/"):
        html = render_template("v2/_plan_card.html", c=c)
    lead = html.index("Mercury won")
    detail = html.index("<summary>Details</summary>")
    assert lead < detail and "This plan is not offered" not in html, html
    assert "Step 2 is refused by its own preview" in html[detail:]
