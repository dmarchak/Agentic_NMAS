"""C511 (the operator, 2026-10-05, the throwaway session's Part 6): since C501 a deploy saves to
startup only once verify passes (`pipeline._stage_save_startup`, per device in
`ctx.saved_startup`), and neither the receipt nor the result card said so, so "saved" and
"running and not saved" read alike. Every carried field is drawn.

The receipt row carries `saved_startup` (`receipts._saved_startup`: saved, not saved with why,
or not run with why); the result names it per device, a not-saved device is never green and is
said once on the device page's card, with Persist as the way on; coverage's apply-job card
draws it in each device's evidence.
"""

import pytest

from modules.nsot.receipts import rows_for


def _result(**over):
    """One device's result as `routes/deploy._deploy_one` returns it."""
    base = {"device": "r2", "outcome": "deployed", "commands": ["ntp server 192.0.2.5"],
            "stage": "", "reason": "", "rolled_back": False, "program_hash": "h",
            # A deploy saves only once verify passes, so its result records the pass (C994: a
            # sent row with no verify recorded is drawn unverified, never green).
            "verify": {"ok": True, "issues": [], "checked_protocols": [], "pre": {},
                       "post": {}},
            "saved_startup": {"ok": True}}
    base.update(over)
    return base


def _row(**over):
    (row,) = rows_for({"results": [_result(**over)], "golden": {}}, list_name="Lab",
                      command_hashes={"r2": "h"},
                      action="deploy", actor="op@example.invalid", actor_kind="person")
    return row


class TestTheReceiptRow:

    def test_saved(self):
        assert _row()["saved_startup"] == {"state": "saved", "detail": ""}

    def test_not_saved_carries_why(self):
        row = _row(saved_startup={"ok": False, "error": "after write memory the startup "
                                                        "config still lacks the change"})
        assert row["saved_startup"]["state"] == "not_saved"
        assert "still lacks the change" in row["saved_startup"]["detail"]

    @pytest.mark.parametrize("over, why", [
        ({"outcome": "failed", "rolled_back": True, "stage": "verify"}, "rolled back"),
        ({"outcome": "refused", "commands": []}, "nothing was sent"),
        ({"outcome": "failed", "stage": "deploy"}, "stopped at deploy"),
        ({}, "the save did not run"),
    ])
    def test_not_run_says_why(self, over, why):
        row = _row(**dict(over, saved_startup={}))
        assert row["saved_startup"]["state"] == "not_run" and why in row["saved_startup"][
            "detail"], row["saved_startup"]

    def test_the_pipelines_own_field_reaches_the_result(self):
        """`_deploy_one` reads `saved_startup` off the pipeline's result by the device's
        address: the field name is the pipeline's (a parse of the route, never a substring)."""
        import ast
        import inspect

        import routes.deploy as D
        from modules.pipeline import PipelineContext

        tree = ast.parse(inspect.getsource(D._deploy_one))
        keys = {k.value for n in ast.walk(tree) if isinstance(n, ast.Dict)
                for k in n.keys if isinstance(k, ast.Constant)}
        attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        assert "saved_startup" in keys and "saved_startup" in attrs
        assert "saved_startup" in PipelineContext.__dataclass_fields__


class TestTheResult:

    def _out(self, **over):
        from modules.preview_confirm import operation_result
        return operation_result([_row(**over)], {}, {"ok": True, "written": 1}, "deploy")

    def test_saved_is_said_and_green(self):
        out = self._out()
        assert out["level"] == "success"
        assert out["targets"][0]["saved"]["words"] == "Saved to startup after verify"

    def test_not_saved_is_never_green_and_is_a_thing_not_done(self):
        out = self._out(saved_startup={"ok": False, "error": "timed out"})
        assert out["level"] == "partial"
        (item,) = [i for i in out["did_not"]["items"] if i["kind"] == "not_saved"]
        assert "NOT saved to startup" in item["text"] and "timed out" in item["text"]
        assert "Persist" in item["text"]

    def test_a_device_saved_away_from_its_intent_is_said_and_never_green(self):
        """C3586: the save judges each capture against committed intent (`save_golden`'s
        ``intent``, kept by the batch as ``intent_match``); a device recorded at a config that
        departs is a thing not done, in `intent_match.explain`'s words, and the result is not
        green. One recorded at its intent, or judged unknown, adds nothing."""
        from modules.preview_confirm import operation_result
        from tests.test_read_account_fleet import DEPARTS

        def result(match):
            golden = {"ok": True, "commit": "c0ffee1234567", "devices": ["r2"],
                      "intent_match": {"r2": match}}
            return operation_result([_row()], {"golden": golden},
                                    {"ok": True, "written": 1}, "deploy")

        out = result(DEPARTS)
        assert out["level"] == "partial"
        (item,) = [i for i in out["did_not"]["items"] if i["kind"] == "departs_intent"]
        assert item["target"] == "r2"
        assert item["text"] == (
            "Not at its intent: what was sent is on the device, and its saved config differs "
            "from its committed intent: 1 line on the device that intent does not have "
            "(`logging host 192.0.2.10`). Its Configuration tab shows the lines and the ways to bring "
            "the two together.")
        for fine in (dict(DEPARTS, state="match", removes=0, lines=[]),
                     {"state": "unknown", "why": "no committed intent"}):
            out = result(fine)
            assert out["level"] == "success", out["level"]
            assert not [i for i in out["did_not"]["items"] if i["kind"] == "departs_intent"]

    def test_a_receipt_from_before_says_so(self):
        from modules.preview_confirm import operation_result
        row = _row()
        row.pop("saved_startup")
        out = operation_result([row], {}, {"ok": True}, "deploy")
        assert out["targets"][0]["saved"]["state"] == "unrecorded"


def _render(template, **ctx):
    from flask import render_template

    import app as APP
    with APP.app.test_request_context("/v2/"):
        return render_template(template, **ctx)


class TestTheCardsDrawIt:

    class Ref:
        name = "Lab"

    def _card(self, **over):
        from modules import device_actions
        from modules.preview_confirm import operation_result

        result = operation_result([_row(**over)], {}, {"ok": True, "written": 1}, "deploy")
        got = {"state": "done", "payload": {"result": result}}
        c = device_actions.deploy_job_card(self.Ref(), "r2", "job1", got)
        return _render("v2/_deploy.html", c=dict(c, back=""))

    def test_c1275_a_receipt_s_bare_authorised_line_is_drawn_with_no_reason_said(self):
        """C1275: a receipt from before reasons were kept holds each authorised line as a
        bare string, which the device's deploy card drew as an empty `<code></code>:`. It is
        read in the one shape (`authorisation.normalise`): the line drawn, and "no reason
        recorded" said in its place; a line with its reason draws as before."""
        import re

        from modules import device_actions
        from modules.preview_confirm import operation_result

        row = _row()
        # As an older receipt holds it on disk: the bare line, then today's shape.
        row["authorised"] = ["no service password-encryption",
                             {"line": "ip http server", "reason": "the lab's own web check"}]
        result = operation_result([row], {}, {"ok": True, "written": 1}, "deploy")
        got = {"state": "done", "payload": {"result": result}}
        c = device_actions.deploy_job_card(self.Ref(), "r2", "job1", got)
        html = re.sub(r"\s+", " ", _render("v2/_deploy.html", c=dict(c, back="")))
        assert "With your reasons" in html and "<code></code>" not in html
        assert ("<code>no service password-encryption</code>: no reason recorded (a receipt "
                "from before reasons were kept)") in html
        assert "<code>ip http server</code>: the lab&#39;s own web check" in html

    def test_the_device_card_says_saved(self):
        assert "Saved to startup after verify." in self._card()

    def test_the_device_card_says_not_saved_once_with_its_way_on(self):
        html = self._card(saved_startup={"ok": False, "error": "timed out"})
        assert html.count("NOT saved to startup") == 1, "said once"
        assert "timed out" in html and "Save it with Persist" in html

    def test_the_device_card_says_why_nothing_was_saved(self):
        html = self._card(outcome="failed", rolled_back=True, stage="verify", saved_startup={})
        assert "Not saved to startup: the change was rolled back" in html

    def test_the_apply_job_card_draws_it_in_the_evidence(self):
        from modules.preview_confirm import operation_result

        result = operation_result([_row(saved_startup={"ok": False, "error": "timed out"})],
                                  {}, {"ok": True, "written": 1}, "deploy")
        from modules import deploy_job
        j = {"job": "job1", "state": "done", "payload": {"result": result}}
        html = _render("v2/_apply_job.html", j=j, job="job1", arrivals=None,
                       run=deploy_job.run_card(j, "Lab"))
        evidence = html.split('class="apply-evidence"')[1].split("</details>")[0]
        assert "NOT saved to startup" in evidence and "timed out" in evidence
