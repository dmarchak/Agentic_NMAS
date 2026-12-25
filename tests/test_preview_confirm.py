"""Stage 7.1: the preview-then-confirm contract. One builder, one renderer.

NSOT_STAGE7_PLAN.md section 2, pattern 1. Every preview had its own renderer,
and each dropped something: D4 (the deploy wizard drew the diff in place of
the program), C27 (the restore preview never drew the lines to add). So the
server builds six parts with one helper (`modules/preview_confirm.py`) and
one renderer draws them: today's `static/js/nmas_preview_confirm.js` until it left with
today's index at 7.8 (2026-10-17, P7-27); on v2 the shared parts
(`templates/v2/_preview_parts.html`) and the cards drawn from the same parts (the device page's
Deploy…, the batch's card).

**The six parts are a FLOOR, not a template** (the operator, 2026-09-27): a
part with nothing to say states it, because an empty section and a missing
one read the same to a person. The builder refuses a silent part.

Renders are v2's templates through the app's own Jinja (`tests/payload_render.py`), and the
screen-level ones use a REAL plan (`payload_providers.deploy_plan`).
"""

import os
import re

import pytest

from modules import preview_confirm as pc
from tests import payload_providers as P
from tests.payload_render import (render_deploy_card_v2, render_operation_result_v2,
                                  render_preview_v2)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONFIRM = {"may": True, "actor": "a@example.invalid", "kind": "person",
           "statement": "You are confirming as a@example.invalid."}


def _target(**over):
    t = {"name": "r1", "state": "deployable", "selectable": True, "select_data": {},
         "program": {"lines": ["interface Loopback9", " description x", "exit"]},
         "operands": [{"name": "capture hash", "value": "abc"}],
         "gates": [pc.gate("template approved", "pass")]}
    t.update(over)
    return t


def _preview(**over):
    kw = {"action": "test", "summary": "Do a thing to r1.", "targets": [_target()],
          "what_not": [], "nothing_left_out": "Nothing is left out.", "confirm": CONFIRM}
    kw.update(over)
    return pc.build(**kw)


class TestTheBuilderRefusesASilentPart:
    """Each floor, one at a time, with the control that a full preview builds."""

    def test_a_complete_preview_builds(self):
        assert _preview()["parts"] == list(pc.PARTS)

    @pytest.mark.parametrize("over,part", [
        ({"summary": ""}, "part 1"),
        ({"targets": []}, "part 1"),
        ({"nothing_left_out": ""}, "part 2"),
        ({"targets": [_target(program={"lines": []})]}, "part 3"),
        ({"targets": [_target(operands=[])]}, "part 4"),
        ({"targets": [_target(gates=[])]}, "part 5"),
        ({"confirm": {"may": True}}, "part 6"),
        ({"explain": {"nowhere": [{"concept": "x", "text": "y"}]}}, "no such part"),
    ])
    def test_each_floor(self, over, part):
        with pytest.raises(pc.PreviewIncomplete, match=part):
            _preview(**over)

    def test_an_empty_program_that_says_so_builds(self):
        """The floor is a sentence, not content: nothing to send is a real
        answer when it is stated."""
        p = _preview(targets=[_target(program={"lines": [], "none": "Nothing to send."})])
        assert p["targets"][0]["program"]["none"] == "Nothing to send."

    def test_an_unknown_gate_state_is_refused(self):
        with pytest.raises(pc.PreviewIncomplete):
            pc.gate("x", "probably")


class TestTheRendererDrawsEveryPart:
    """v2's shared parts (`templates/v2/_preview_parts.html`, the drawing of a component-built
    preview on NetBox and onboarding). Today's renderer drew six marked parts in order, said
    "nothing is left out" in an empty what-not part and refused a preview whose parts
    disagreed; it left with today's index at 7.8 (2026-10-17, P7-27). v2's parts draw no
    what-not section when it is empty (the register row named in the P7-27 commit)."""

    def test_every_part_is_drawn(self):
        p = _preview(what_not=[{"target": "r1", "kind": "residue", "text": "Left: x."}])
        html = render_preview_v2(p)
        assert "Do a thing to r1." in html                        # what
        assert "interface Loopback9" in html                      # program
        assert "<dt>capture hash</dt><dd>abc</dd>" in html         # operands
        assert "template approved" in html                        # gates
        assert "Left: x." in html                                 # what_not

    def test_the_parts_repeat_per_target(self):
        html = render_preview_v2(_preview(targets=[_target(), _target(name="r2")]))
        assert html.count("Checked now, and at your confirm") == 2
        assert html.count("<dt>capture hash</dt>") == 2

    def test_an_empty_program_draws_its_sentence(self):
        html = render_preview_v2(_preview(
            targets=[_target(program={"lines": [], "none": "Nothing will be sent: X."})]))
        assert "Nothing will be sent: X." in html

    def test_every_gate_state_is_drawn_in_words(self):
        gates = [pc.gate(s, s) for s in pc.GATE_STATES]
        html = render_preview_v2(_preview(targets=[_target(gates=gates)]))
        drawn = re.findall(r'<span class="badge [^"]*">([^<]+)</span> <span>([a-z_]+)</span>',
                           html)
        assert {state: words for words, state in drawn} == {
            "pass": "passed", "fail": "FAILS", "not_applicable": "not applicable",
            "at_apply": "at confirm", "not_reached": "not established"}



class TestTheDeployScreen:
    """The real plan (`/deploy/plan` until 7.8), drawn by v2's Deploy… card."""

    def test_what_not_states_nothing_when_there_is_no_residue(self, monkeypatch):
        """The fixture's intent is a superset of its capture: no residue, and
        its one device is not blocked. The part is still drawn, and says so."""
        plan = P.deploy_plan(monkeypatch)
        assert plan["preview"]["what_not"]["items"] == []
        host = plan["devices"][0]["device"]
        html = render_deploy_card_v2(plan, host)
        assert f"Nothing: {host} holds no line its committed intent lacks." in html
        assert "No line is removed that you did not tick." in html


    def test_the_apply_time_checks_are_never_drawn_as_passed(self, monkeypatch):
        plan = P.deploy_plan(monkeypatch)
        gates = {g["name"]: g["state"] for g in plan["preview"]["targets"][0]["gates"]}
        assert gates["device and capture unchanged since this preview"] == "at_apply"
        assert gates["credential unchanged"] == "at_apply"

    def test_every_blocking_condition_has_a_gate_by_name(self, monkeypatch):
        """The plan's UNDRAWN promise, kept: each condition that blocks a
        deploy is a named gate, not only a sentence."""
        plan = P.deploy_plan(monkeypatch)
        names = {g["name"] for g in plan["preview"]["targets"][0]["gates"]}
        assert {"template approved", "committed intent", "template reproduces the device",
                "every line modelled or acknowledged", "printable ASCII",
                "lines needing a reason", "blocked change"} <= names

    def test_c1788_no_line_needing_a_reason_is_a_pass_said_never_not_applicable(
            self, monkeypatch):
        """The real plan's device with no dangerous, re-added secret or removed line: the check
        ran on every line and found none, so it passes and says so. The fixture's own program
        holds one (`shutdown`), with no reason given: a fail, as before."""
        plan = P.deploy_plan(monkeypatch)
        d = plan["devices"][0]
        assert pc.needs_reason(d), "the fixture's dangerous line, the control"

        def reason_gate(entry):
            gates = pc.deploy_preview([entry], None)["targets"][0]["gates"]
            return next((g["state"], g["detail"]) for g in gates if g["name"] == pc.REASON_GATE)

        assert reason_gate(d)[0] == "fail"
        clean = dict(d, dangerous=[], secret_readded=[], removals={})
        assert reason_gate(clean) == ("pass", "none in this program")

    def test_a_device_that_could_not_be_built_reached_no_gate(self):
        """A check that did not run is `not_reached`: neither a pass nor
        "not applicable"."""
        p = pc.deploy_preview([{"device": "r9", "deployable": False,
                                "blocking_reasons": ["no golden config"],
                                "to_add": [], "removal_warnings": []}], None)
        gates = p["targets"][0]["gates"]
        assert gates[0] == pc.gate("artifact built", "fail", "no golden config")
        assert {g["state"] for g in gates[1:]} == {"not_reached"}
        assert p["what"]["targets"][0]["selectable"] is False


class TestTheCaptureGateSaysWhatItCompares:
    """C78. The gate read "device unchanged since capture: re-read at apply",
    and the apply re-read the STORED capture, never the device. Both
    previews and the deploy wizard's summary said so. The sentence then named
    what was compared and what was not; since C78 was built (2026-10-07) the
    device is compared too (tests/test_device_compared_at_apply.py)."""

    def test_the_gate_names_the_stored_capture_and_the_device(self, monkeypatch):
        plan = P.deploy_plan(monkeypatch)
        gate = {g["name"]: g for g in plan["preview"]["targets"][0]["gates"]}[
            "device and capture unchanged since this preview"]
        assert "stored capture is re-read" in gate["detail"]
        assert "skipped as drifted, with nothing sent" in gate["detail"]

    def test_no_screen_claims_the_device_is_re_read(self):
        # Today's re-apply dialog (partials__golden_repo.3.js) and deploy wizard
        # (partials__deploy_wizard.1.js) left at 7.8 (2026-10-17); v2's templates are held.
        from tests.source_index import tracked

        v2 = tracked("templates/v2", suffix=".html", recursive=False)
        assert len(v2) > 50
        for f in v2:
            assert "Each device is re-read" not in open(f, encoding="utf-8").read(), f
        src = open(os.path.join(ROOT, "modules", "preview_confirm.py"), encoding="utf-8").read()
        assert "a changed device is skipped" not in src

    def test_the_apply_compares_the_stored_capture(self):
        """What the sentence now says, read from the code it describes: the
        apply's "fresh" capture is the stored one the plan used."""
        src = open(os.path.join(ROOT, "routes", "deploy.py"), encoding="utf-8").read()
        assert src.count("fresh_captures[hostname] = captured") == 2


class TestConfirmSaysWho:
    def test_a_person_is_named(self, monkeypatch):
        plan = P.deploy_plan(monkeypatch)
        c = plan["preview"]["confirm"]
        # The person is named in the statement; there is no separate `actor`
        # echo (7.1: read by nothing, since the apply records the verified one).
        assert c["may"] is True and "actor" not in c
        # Board E2a: named by display name (the part of the identity before the "@").
        assert c["statement"] == "You are confirming as test-person."

    def test_no_identity_is_a_stated_refusal_and_the_button_says_it(self, monkeypatch):
        """With nobody verified the part refuses in words, and v2's Deploy… card fails its
        verified-person check and offers no confirm (today's renderer drew the refusal on its
        button until P7-27)."""
        from modules import identity

        plan = P.deploy_plan(monkeypatch)
        monkeypatch.setattr(identity, "identify", lambda _r: identity.Identity())
        part = pc.confirm_part(None)
        assert part["may"] is False and part["statement"].startswith("You may not confirm")
        html = render_deploy_card_v2(plan, plan["devices"][0]["device"])
        assert "<strong>You are a verified person</strong>: You may not confirm" in html
        assert "op-confirm" not in html

    def test_the_button_control(self, monkeypatch):
        """Control for the one above: a person passes the check, by name."""
        plan = P.deploy_plan(monkeypatch)
        html = render_deploy_card_v2(plan, plan["devices"][0]["device"])
        assert "<strong>You are a verified person</strong>" not in html
        assert "You are a verified person: " in html



# RETROFITTED, RETROFIT_PENDING and the checks over them (each of today's screens calling the
# component and drawing no preview part itself) left with today's last screens at 7.8
# (2026-10-17, P7-27): no script of today's is left to retrofit. v2 draws a component-built
# preview with its shared parts (`templates/v2/_preview_parts.html`) or a card of its own, and
# its confirms are one pattern (tests/test_v2_one_confirm.py).


class TestNoSecondImplementation:
    def test_the_old_renderers_are_gone_everywhere(self):
        """The deploy wizard's own renderers and onboarding's review, which the component
        replaced (7.1), were held gone in their two scripts until both scripts left at 7.8
        (2026-10-17, P7-25); held now across every script still shipped."""
        from tests.source_index import tracked

        scripts = tracked("static/js", suffix=".js", recursive=False)
        assert len(scripts) > 10
        for path in scripts:
            src = open(path, encoding="utf-8").read()
            for gone in ("function _programHtml", "function _attributionHtml",
                         "function _deviceCard", "function onboardReviewHtml"):
                assert gone not in src, (path, gone)



class TestAProgramSentNowhereDoesNotSaySent:
    """C127: the program part said "Exactly these N line(s) will be sent" for
    every preview, and two of them send nothing: a capture READS a device
    (the lines are what will be recorded) and onboarding writes a startup
    config to no device. The program's title says where the lines go; with none, the
    deploy's sentence stands (the control). Drawn by v2's shared parts (today's renderer, which
    drew a caption, until P7-27)."""

    def test_onboarding_says_where_the_lines_go(self):
        from modules.preview_confirm import onboard_preview
        plan = {"hostname": "r9", "list_name": "default", "platform": "cisco_ios",
                "mgmt_ip": "192.0.2.9", "blocking_reasons": [], "advisories": []}
        p = onboard_preview(plan, "hostname r9\n!\nend\n",
                            {"may": True, "actor": "a@example.com", "kind": "person",
                             "statement": "You are confirming as a@example.com."})
        out = render_preview_v2(p)
        assert "will be sent" not in out
        assert "What will be created (on no device)" in out

    def test_capture_says_it_reads(self, monkeypatch, tmp_path):
        """From the real capture preview (r2 with the host's exact break, so the program part
        has lines); the device page's Capture card draws it (tests/test_device_capture_v2.py,
        `test_it_draws_every_part_the_mockup_drew`)."""
        d = P.capture_preview(monkeypatch, tmp_path)
        assert any(t["program"]["lines"] for t in d["preview"]["targets"]), "floor"
        assert d["preview"]["titles"]["program"] == "What will change in its saved config"
        assert all(t["program"].get("caption") for t in d["preview"]["targets"])

    def test_without_a_caption_the_deploy_sentence_stands(self):
        out = render_preview_v2(_preview())
        assert "What will be sent" in out



class TestResidueIsDrawnInItsSection:
    """A residue line alone names nothing ("description retired uplink will
    NOT be removed", on which interface?). Found by the first real residue
    fixture, 2026-09-27: each line now carries its section."""

    R3 = os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", "r3.cfg")

    def test_a_nested_line_gets_every_header(self):
        from modules.nsot.deploy import residue_in_context

        running = open(self.R3, encoding="utf-8").read()
        got = residue_in_context(["  neighbor 198.51.100.1 prefix-list NO-PRIVATE out"],
                                 running)
        assert got == ["router bgp 65001", " address-family ipv4",
                       "  neighbor 198.51.100.1 prefix-list NO-PRIVATE out"]

    def test_two_lines_in_one_section_share_their_headers(self):
        from modules.nsot.deploy import residue_in_context

        running = open(self.R3, encoding="utf-8").read()
        got = residue_in_context(["  neighbor 198.51.100.1 activate",
                                  "  neighbor 198.51.100.1 prefix-list NO-PRIVATE out"], running)
        assert got.count("router bgp 65001") == 1 and len(got) == 4

    def test_a_line_it_cannot_place_is_reported_not_dropped(self):
        from modules.nsot.deploy import residue_in_context

        assert residue_in_context([" no such line"], "hostname x\n") == [" no such line"]

    def test_a_line_left_on_one_interface_is_placed_there_alone(self):
        """C4550: r3 holds ` no mop enabled` on four interfaces; intent dropping it from
        Gi3 leaves it there only, and the preview names Gi3, not all four. Text alone
        placed it under every interface holding the same line."""
        from modules.nsot.deploy import merge_diff, residue_in_context

        running = open(self.R3, encoding="utf-8").read()
        held = [l for l in running.splitlines() if l == " no mop enabled"]
        assert len(held) >= 4, "floor: the line is on several interfaces"
        out, section = [], None
        for l in running.splitlines():
            section = l if not l.startswith(" ") else section
            if section == "interface GigabitEthernet3" and l == " no mop enabled":
                continue
            out.append(l)
        m = merge_diff("\n".join(out) + "\n", running)
        got = residue_in_context(m["removal_warnings"], running, keyed=m["residue_keyed"])
        assert got == ["interface GigabitEthernet3", " no mop enabled"]

    def test_the_deploy_plan_places_it_there_alone(self, monkeypatch):
        """C4550 through THE deploy plan (`tests/deploy_core.py`), so the route passes the
        planner's keyed residue, not the text alone."""
        import routes.deploy as rd
        from modules.nsot.render_artifact import build_artifact
        from tests import deploy_core

        running = open(self.R3, encoding="utf-8").read()
        out, section = [], None
        for l in running.splitlines():
            section = l if not l.startswith(" ") else section
            if section == "interface GigabitEthernet3" and l == " no mop enabled":
                continue
            out.append(l)
        intent = "\n".join(out) + "\n"

        def _fake(list_name, hostname, cache=None):
            artifact = build_artifact(hostname, running, "cisco_xe", template_approved=True)
            return (artifact, running, {"hostname": hostname, "ip": "203.0.113.24"}), ""

        monkeypatch.setattr(rd, "_artifact_for", _fake)
        monkeypatch.setattr("modules.nsot.deploy.prepare_device", lambda a: {"config": intent})
        monkeypatch.setattr(rd, "_attribute_additions", lambda *a, **k: {})
        entry = deploy_core.plan({"devices": ["r3"]})["devices"][0]
        assert entry["removal_warnings"] == [" no mop enabled"], entry.get("removal_warnings")
        assert entry["residue_in_context"] == ["interface GigabitEthernet3", " no mop enabled"]

    def test_the_real_plan_draws_the_interface_with_its_line(self, monkeypatch):
        """THE plan's residue on v2's Deploy… card (today's renderer until P7-27): each line
        with its section, under merge-only."""
        import html as _html

        plan = P.deploy_plan_with_residue(monkeypatch)
        host = plan["devices"][0]["device"]
        html = _html.unescape(render_deploy_card_v2(plan, host))
        part = html[html.index('id="removal"'):html.index("What will not happen")]
        assert "interface GigabitEthernet0/3 > " in part and "retired uplink" in part
        assert 'data-concept="merge-only"' in part


class TestTheResultHalf:
    """7.1 step 2: what happened, drawn the way what-will-happen is, built
    from the receipt rows the apply wrote. Colour is the server's `level`
    only, and every field is escaped by the one renderer (C88's class)."""

    def _row(self, **over):
        row = {"device": "s4", "outcome": "deployed", "sent": True,
               "program": ["interface Gi0/2", " shutdown", "exit"],
               "program_hash": "a" * 16, "confirmed_hash": "a" * 16,
               "matches_confirmed": True, "reason": "", "stage": "",
               "checks": {"ran": True, "ok": True, "issues": [], "checked_protocols": ["ospf"],
                          "neighbours": {"ospf": [5, 5]}, "routes": [13, 13],
                          "interfaces_up": [7, 7], "pending_convergence": []},
               "rollback": {"performed": False, "commands": [], "not_undone": []}}
        row.update(over)
        return row

    def _result(self, rows, receipt_ok=True, **report):
        return pc.operation_result(rows, report, {"ok": receipt_ok, "written": len(rows),
                                                  "error": "" if receipt_ok else "disk full"},
                                   "deploy")

    def test_green_only_when_nothing_qualifies_it(self):
        assert self._result([self._row()])["level"] == "success"

    @pytest.mark.parametrize("change,level", [
        ({"matches_confirmed": False}, "partial"),
        ({"matches_confirmed": None}, "partial"),
        ({"checks": {"ran": True, "ok": False, "issues": ["ospf 5 -> 3"],
                     "checked_protocols": ["ospf"]}}, "partial"),
        ({"outcome": "failed"}, "failed"),
    ])
    def test_each_qualification_takes_the_green_away(self, change, level):
        assert self._result([self._row(**change)])["level"] == level

    def test_an_unwritten_receipt_is_not_success(self):
        """The change happened and its record did not."""
        r = self._result([self._row()], receipt_ok=False)
        assert r["level"] == "partial" and "RECEIPT NOT WRITTEN" in r["record"]["statement"]

    def test_one_refused_among_done_is_partial(self):
        rows = [self._row(), self._row(device="s3", outcome="refused", sent=False,
                                       reason="the exact command list changed")]
        r = self._result(rows)
        assert r["level"] == "partial"
        assert [i["target"] for i in r["did_not"]["items"]] == ["s3"]

    def test_the_renderer_draws_six_parts_and_the_level(self):
        """v2's batch card (`templates/v2/_apply_job.html`; today's renderer until P7-27):
        the level as its badge, what happened, what was sent with the match, what verify
        checked, the record and what is not watched."""
        html = render_operation_result_v2(self._result([self._row()]))
        assert '<span class="badge badge-ok">Done</span>' in html
        assert "1 of 1 device(s) deployed" in html
        assert "interface Gi0/2\n shutdown\nexit" in html
        assert "matches the program you confirmed" in html
        assert "Verify passed, checking ospf." in html
        assert "Receipt: 1 device row(s) recorded" in html

    def test_a_partial_result_is_never_drawn_green(self):
        html = render_operation_result_v2(self._result([self._row(matches_confirmed=False)]))
        assert "badge-ok" not in html.split("</h2>", 1)[0]
        assert '<span class="badge badge-warn">Partly done</span>' in html
        assert "DOES NOT MATCH the program you confirmed" in html

    def test_device_text_is_escaped(self):
        """C88's class: markup in a device name or a reason is drawn as text."""
        evil = '<img src=x onerror="alert(1)">'
        rows = [self._row(device=evil, outcome="failed", sent=False, reason=evil)]
        html = render_operation_result_v2(self._result(rows))
        assert evil not in html and "&lt;img src=x onerror=" in html

    # Today's renderer refused a result whose parts disagreed with its own (`data-pr-mismatch`)
    # and turned the level into a toast's; both left with it at 7.8 (P7-27). v2's cards draw a
    # result by its keys and raise no toast (tests/test_v2_pages.py).

    def test_the_builder_refuses_a_silent_part(self):
        with pytest.raises(pc.ResultIncomplete, match="part 4"):
            pc.build_result(action="deploy", level="success", summary="x",
                            targets=[{"name": "s4", "sent": {"none": "nothing"},
                                      "checks": {"ran": False}}],
                            did_not=[], nothing_left_out="none", record={"statement": "s"},
                            not_watched="w")



# TestATintedBlockSetsItsOwnTextColour (today's renderer's `bg-body-tertiary` blocks each paired
# with `text-body`, the NetBox sync card's unreadable code blocks, 2026-09-28) left with today's
# renderer and Bootstrap at 7.8 (2026-10-17, P7-27). v2 colours by tokens with dark values
# (tests/test_v2_theme.py).


def test_c1520_the_gate_names_each_stale_acknowledgement_masked():
    """C1520: "every line modelled or acknowledged" failed on "1 stale acknowledgement(s)"
    naming no line, so a person could not tell which to drop. It names each, masked as a
    preview's every line is, and where it is dropped; at most three, then an ellipsis."""
    stale = ["snmp-server community s3cr3t-value RO", "ip something now modelled"]
    gates = {g["name"]: g for g in pc._deploy_gates(
        {"template": "t", "template_approved": True, "stale_acknowledgements": stale}, "")}
    g = gates["every line modelled or acknowledged"]
    assert g["state"] == "fail"
    assert g["detail"].startswith("2 stale acknowledgement(s), no longer unmodelled: ")
    assert "'ip something now modelled'" in g["detail"] and "s3cr3t-value" not in g["detail"]
    assert "snmp-server community" in g["detail"], "the line named, its value masked"
    assert g["detail"].endswith("Edit on the device's Intent tab draws each unticked, and "
                                "writing the ticked lines drops it")
    many = pc._deploy_gates({"template": "t", "stale_acknowledgements": [f"line {i}"
                                                                         for i in range(5)]}, "")
    (m,) = [x for x in many if x["name"] == "every line modelled or acknowledged"]
    assert "'line 2'…" in m["detail"] and "line 3" not in m["detail"]


def test_c1199_add_device_s_credential_source_is_the_one_create_generates():
    """C1199 (the operator, W4): Add device's review read "Credential source: (not resolved)",
    a failure's words, for every device: no plan resolves a credential, since Create generates
    the one-time bootstrap credential and holds it as the device's own
    (onboard.bind_credentials_step). The operand says that; a plan that names a source keeps it."""
    from modules.preview_confirm import onboard_preview

    def source(**extra):
        plan = {"hostname": "edge1", "list_name": "default", "platform": "cisco_ios",
                "mgmt_ip": "192.0.2.9", "blocking_reasons": [], "advisories": [], **extra}
        return {o["name"]: o["value"] for t in onboard_preview(plan, "hostname edge1\n", CONFIRM)
                ["targets"] for o in t["operands"]}["Credential source"]

    said = source()
    assert "not resolved" not in said
    assert said.startswith("a one-time bootstrap credential, generated at Create"), said
    assert source(cred_source="device-override") == "device-override"


class TestAReplacedSettingIsCountedReplaced:
    """C1787 (the operator, from the walk, 2026-10-26): a description replaced on a device read
    "1 to add, 1 absent from intent" among the operands beside "Left on the device: Nothing".
    The plan's own pair (classify_diff's replace list) makes it "1 replaced"; a line truly left
    on the device is still counted as absent."""

    @staticmethod
    def _operand(entry):
        ops = pc.deploy_preview([entry], None)["targets"][0]["operands"]
        return next(o["value"] for o in ops if o["name"] == "intent vs capture")

    def test_c1787_a_replaced_description_reads_one_replaced(self, monkeypatch):
        from modules.nsot.deploy import classify_diff
        plan = P.deploy_plan(monkeypatch)
        d = plan["devices"][0]
        swapped = classify_diff("interface GigabitEthernet1\n description core uplink\n",
                                "interface GigabitEthernet1\n description old uplink\n")
        assert len(swapped["replace"]) == 1 and swapped["residue"] == [], "the control"
        drift = {"adds": 1, "removes": 1, "reordered": 0, "differs": True}
        assert self._operand(dict(d, intent_drift=drift, replace=swapped["replace"])) == (
            "0 to add, 1 replaced, 0 absent from intent (left on the device), 0 reordered")
        # The same counts with no pair in the plan: the line is truly left on the device.
        assert self._operand(dict(d, intent_drift=drift, replace=[])) == (
            "1 to add, 1 absent from intent (left on the device), 0 reordered")
        # A pair the drift does not count never drives a count below zero.
        assert self._operand(dict(d, intent_drift=dict(drift, removes=0),
                                  replace=swapped["replace"])) == (
            "1 to add, 0 absent from intent (left on the device), 0 reordered")
        assert self._operand(dict(d, intent_drift={"differs": False})) == "no difference"


class TestTheReceiptsLesserVerifyLines:
    """C1283 (its narrower half): the deploy result cards draw, through `verify_words`, the
    receipt's lines today's renderer drew: the protocols checked because intent declares them,
    BGP watched to its hold time (held, fell, unreadable or not watched, and why), OSPF to its
    dead interval, route counts read and not compared, and what was still converging. The
    checks are built by the receipt's own builder from a pipeline result's verify record."""

    @staticmethod
    def _words(verify, pending=()):
        from modules.nsot.receipts import _checks
        checks = _checks({"outcome": "deployed", "commands": ["interface Loopback0"],
                          "verify": dict({"ok": True, "pre": {}, "post": {},
                                          "declared_protocols": ["bgp"],
                                          "checked_protocols": ["bgp"]}, **verify),
                          "pending_convergence": list(pending)})
        return pc.verify_words(checks)

    def test_c1283_the_receipt_s_notes_on_what_verify_could_check_are_said(self):
        words = self._words({"declared_protocols": None, "checked_protocols": []})
        assert words == [
            "No target intent is known, so the protocols checked are only those the device ran "
            "before the change",
            "No routing protocol on this device: the neighbour check does not apply"], words

    def test_c1283_each_lesser_line_is_said(self):
        words = self._words(
            {"from_intent": ["ospf"], "routes_compared": False,
             "bgp_watch": {"state": "converged", "hold_s": 180, "basis": "the default",
                           "watched_s": 184},
             "ospf_watch": {"state": "failed", "dead_s": 40, "basis": "Loopback0's",
                            "watched_s": 41}},
            pending=["edge1: routes 12 → 14 (still rising after 30s)"])
        assert words == [
            "Checked because intent declares it, not run before the change: ospf",
            "BGP read again 184 s after the push, past its hold time of 180 s (the default): "
            "held",
            "OSPF read again 41 s after the push, past its dead interval of 40 s "
            "(Loopback0's): fell",
            "Route counts not compared: this run's verify did not check route retention",
            "Still converging: edge1: routes 12 → 14 (still rising after 30s)"], words

    def test_c1283_a_watch_not_made_says_why_and_nothing_recorded_says_nothing(self):
        words = self._words({"bgp_watch": {"state": "skipped",
                                           "why": "every line is management or cosmetic"},
                             "routes_compared": True})
        assert words == ["BGP not watched to its hold time: every line is management or "
                         "cosmetic"], words
        # A receipt from before these were recorded (routes_compared absent) says nothing.
        assert self._words({}) == []
