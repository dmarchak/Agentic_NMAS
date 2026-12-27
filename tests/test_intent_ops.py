"""Revert and retry from the Device page (7.3), through the real routes and
`intent_ops`, on a real repository: r2's REAL config as its golden, full
intent seeded from it, then two intent edits, A and B.

Revert undoes ONE commit's change and keeps every later one; retry lifts a
rollback block with a stated reason. Two defects found building them: C213
(the retry log erased by one torn read) and C214 (any revert lifted the
rollback block). And C215, the deploy plan reading the ACTIVE list's
inventory, is pinned here with the plan's own `_artifact_for`.

The preview and result models are read through the v2 device page's Revert intent… and Retry
rolled-back change… cards (`/v2/device/<name>/revert` and `/retry` and their confirms;
`tests/v2_card_models.py`): today's JSON routes, POST /templatize/revert/* and
/templatize/retry/*, and their client, nmas_intent_ops.js, left at 7.8 (2026-10-17, P7-24).
What the cards draw is tests/test_device_revert_retry_v2.py's.
"""

import os
import subprocess

import pytest

from tests.conftest import TEST_PERSON
from tests.test_seed_intent import LIST, build_seed_lab
from tests.v2_card_models import spying, the_one

HOST = "r2"
FAILED = ["interface GigabitEthernet2", " description CHANGED-BY-A", "exit"]


def _git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True,
                          text=True).stdout.strip()


def _edit(repo, mutate, subject):
    from modules.nsot import hostvars
    from modules.nsot.repo import save_host_vars

    doc = hostvars.read_committed(repo, HOST)
    mutate(doc)
    hostvars.write_committed(repo, doc)
    assert save_host_vars(LIST, [HOST], actor="t", message=subject, source="test")["ok"]
    return _git(repo, "rev-parse", "HEAD")


def _set_description(text):
    def mutate(doc):
        doc["interfaces"][1]["description"] = text
    return mutate


def _add_ntp(doc):
    doc["ntp_servers"] = list(doc.get("ntp_servers") or []) + ["192.0.2.123"]


@pytest.fixture
def lab(tmp_path, monkeypatch):
    from modules.nsot import seed

    lab = build_seed_lab(monkeypatch, tmp_path)
    entry = seed.entry_for(LIST, lab["device"])
    done = seed.apply(LIST, [lab["device"]], {HOST: entry["hash"]}, "t")
    assert done["save"]["ok"], done
    repo = lab["repo"]
    lab["a"] = _edit(repo, _set_description("CHANGED-BY-A"), "host_vars: r2 describe Gi2")
    lab["b"] = _edit(repo, _add_ntp, "host_vars: r2 add an NTP server")
    # Served as the v2 device page reads it: r2 in the list 'Lab' (test_device_seed_v2's own
    # setting-up).
    from tests.test_device_seed_v2 import _serve
    return _serve(lab, monkeypatch)


def _preview(lab, kind, **args):
    """``{"preview": <model>, "commits": [...]}``: the model the v2 card for *kind* (revert or
    retry) is drawn from (`device_actions.intent_op_card`'s fourth argument, masked; a revert
    card's commits too), through GET /v2/device/r2/<kind> with *args* (sha, reason); the
    card's HTML is kept as ``lab["preview_html"]``."""
    from urllib.parse import urlencode

    from modules import device_actions

    with spying(device_actions, "intent_op_card") as calls:
        r = lab["client"].get(f"/v2/device/{HOST}/{kind}?{urlencode(args)}")
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    lab["preview_html"] = r.get_data(as_text=True)
    a, kw = the_one(calls, "intent_op_card")
    assert a[0] == kind
    return {"preview": a[3], "commits": kw.get("commits") or []}


def _confirm(lab, kind, body):
    """The result model the v2 card's result is drawn from (`device_actions.
    intent_op_result_card`'s fourth argument, masked), through POST
    /v2/device/r2/<kind>/confirm with *body*; the card's HTML is kept as
    ``lab["result_html"]``."""
    from modules import device_actions

    with spying(device_actions, "intent_op_result_card") as calls:
        r = lab["client"].post(f"/v2/device/{HOST}/{kind}/confirm", data=body)
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    lab["result_html"] = r.get_data(as_text=True)
    a, _kw = the_one(calls, "intent_op_result_card")
    return a[3]


def _target(d):
    return d["preview"]["what"]["targets"][0]


def _note(lab, applicability):
    """A rollback block recorded against A's change, and the classifier's
    answer fixed (its own tests drive the real one)."""
    from modules.nsot import hostvars
    hostvars.record_rolled_back(lab["repo"], HOST, lab["a"], reason="verify failed",
                                commands=FAILED)
    lab["applicability"] = applicability


@pytest.fixture
def classify(lab, monkeypatch):
    lab["applicability"] = "blocking"
    monkeypatch.setattr("routes.templatize.note_applicability",
                        lambda ln, h, has_intent=None: lab["applicability"])
    return lab


class TestRevertPreview:
    def test_it_draws_the_document_after_the_revert_and_writes_nothing(self, lab):
        head = _git(lab["repo"], "rev-parse", "HEAD")
        d = _preview(lab, "revert", sha=lab["a"][:12])
        t = _target(d)
        assert t["selectable"] and t["select_data"]["sha"] == lab["a"][:12]
        assert t["select_data"]["list"] == LIST, "the list rides to the apply"
        program = d["preview"]["targets"][0]["program"]
        assert any("CHANGED-BY-A" in l for l in program["lines"])
        notes = " ".join(program["notes"][0]["lines"])
        assert "interfaces.GigabitEthernet1.description: 'CHANGED-BY-A' ->" in notes
        said = " ".join(i["text"] for i in d["preview"]["what_not"]["items"])
        assert "Nothing is sent to the device" in said and "later intent commit is kept" in said
        assert _git(lab["repo"], "rev-parse", "HEAD") == head, "a preview commits nothing"
        assert "host_vars" not in _git(lab["repo"], "status", "--porcelain")
        html = lab["preview_html"]
        committed = html[html.index("<h3>What will be committed"):
                         html.index("<h3>What it will not do")]
        assert "CHANGED-BY-A" in committed

    def test_the_default_commit_is_the_one_the_rollback_names(self, lab):
        from modules.nsot import hostvars
        hostvars.record_rolled_back(lab["repo"], HOST, lab["a"], commands=FAILED)
        d = _preview(lab, "revert")
        assert _target(d)["select_data"]["sha"] == lab["a"][:12]
        assert [c["rolled_back"] for c in d["commits"]][:2] == [False, True]

    def test_c337_a_rolled_back_commit_older_than_the_list_stays_the_default(
            self, lab, monkeypatch):
        """The chooser lists the newest REVERT_SHOWN commits and says so; the commit a rollback
        undid, older than those, is listed after them and stays the default."""
        from modules.nsot import hostvars, intent_ops
        monkeypatch.setattr(intent_ops, "REVERT_SHOWN", 1)
        hostvars.record_rolled_back(lab["repo"], HOST, lab["a"], commands=FAILED)
        d = _preview(lab, "revert")
        assert [c["sha"] for c in d["commits"]] == [lab["b"][:12], lab["a"][:12]], d["commits"]
        assert _target(d)["select_data"]["sha"] == lab["a"][:12]
        import html
        assert "The 1 newest of r2's intent commits are listed; older ones are in History." \
            in html.unescape(lab["preview_html"])

    def test_a_later_commit_on_the_same_setting_is_refused_by_name(self, lab):
        _edit(lab["repo"], _set_description("CHANGED-AGAIN"), "host_vars: r2 describe again")
        d = _preview(lab, "revert", sha=lab["a"][:12])
        t = _target(d)
        assert not t["selectable"] and "interfaces.GigabitEthernet1.description" in t["why_not"]


class TestRevertApply:
    def _apply(self, lab, d, **over):
        data = _target(d)["select_data"]
        return _confirm(lab, "revert", {"list": data["list"], "sha": data["sha"],
                                        "hash": data["hash"], **over})

    def test_it_undoes_one_commit_and_keeps_the_later_one(self, classify):
        lab = classify
        res = self._apply(lab, _preview(lab, "revert", sha=lab["a"][:12]))
        assert res["level"] == "success", res
        from modules.nsot import hostvars
        now = hostvars.read_committed(lab["repo"], HOST)
        assert now["interfaces"][1]["description"] != "CHANGED-BY-A"
        assert "192.0.2.123" in now["ntp_servers"], "B, the later commit, is kept"
        msg = _git(lab["repo"], "log", "-1", "--format=%B")
        assert "Source: revert" in msg and f"Reverts: {lab['a']}" in msg
        assert f"Actor: {TEST_PERSON}" in msg and "Actor-Verified: access" in msg
        # The statement names the revert commit, as git records it. (It asserted
        # `"abc" not in` the statement, a needle nothing planted: CI run #249's
        # commit was eabc1973..., and a 3-hex needle hits a sha ~1 time in 100.)
        head = _git(lab["repo"], "rev-parse", "HEAD").strip()
        assert head[:12] in res["record"]["statement"] and "Source: revert" in \
            res["record"]["statement"]
        html = lab["result_html"]
        assert head[:12] in html[html.index("<h3>Recorded"):]

    def test_c214_a_standing_block_is_not_lifted_by_a_revert(self, classify):
        lab = classify
        _note(lab, "blocking")
        res = self._apply(lab, _preview(lab, "revert", sha=lab["b"][:12]))
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(lab["repo"], HOST) is not None, "the block stands"
        assert res["level"] == "partial"
        assert "STANDS" in res["happened"]["summary"]

    def test_c214_a_block_measured_gone_is_cleared(self, classify):
        lab = classify
        _note(lab, "no longer applies")
        res = self._apply(lab, _preview(lab, "revert", sha=lab["a"][:12]))
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(lab["repo"], HOST) is None
        assert res["level"] == "success" and "lifted" in res["happened"]["summary"]

    def test_intent_that_moved_since_the_preview_commits_nothing(self, lab):
        d = _preview(lab, "revert", sha=lab["a"][:12])
        _edit(lab["repo"], lambda doc: doc.update(domain_name="moved.example"),
              "host_vars: r2 domain")
        head = _git(lab["repo"], "rev-parse", "HEAD")
        res = self._apply(lab, d)
        assert res["targets"][0]["outcome"] == "moved"
        assert _git(lab["repo"], "rev-parse", "HEAD") == head

    def test_a_failed_commit_puts_the_file_back(self, lab, monkeypatch):
        before = _git(lab["repo"], "status", "--porcelain")
        d = _preview(lab, "revert", sha=lab["a"][:12])
        monkeypatch.setattr("modules.nsot.repo.save_host_vars",
                            lambda *a, **k: {"ok": False, "error": "planted"})
        res = self._apply(lab, d)
        assert res["targets"][0]["outcome"] == "failed" and res["level"] == "failed"
        assert _git(lab["repo"], "status", "--porcelain") == before, "no residue"

    def test_a_held_device_is_refused_with_nothing_committed(self, lab):
        import threading

        from modules.nsot import device_ops
        d = _preview(lab, "revert", sha=lab["a"][:12])
        held, done = threading.Event(), threading.Event()

        def other():
            with device_ops.hold(LIST, HOST, "deploy", "someone@example.com"):
                held.set()
                done.wait(10)

        t = threading.Thread(target=other)
        t.start()
        try:
            assert held.wait(10)
            res = self._apply(lab, d)
        finally:
            done.set()
            t.join(10)
        assert res["targets"][0]["outcome"] == "busy"
        assert _git(lab["repo"], "log", "-1", "--format=%s").startswith("host_vars: r2 add")

    # test_the_apply_needs_its_list (POST /templatize/revert/apply with no list, 400) left with
    # the route (P7-24): v2's confirm refuses a confirm without its list or hash, in
    # tests/test_device_revert_retry_v2.py (test_a_confirm_without_its_list_or_hash_is_refused).

    def test_a_device_the_list_does_not_hold_is_refused(self, lab):
        """v2's card for a device the list does not hold is never drawn: the device page
        answers 404 naming it (today's POST /templatize/revert/preview answered 404 "not in
        Lab's inventory" until it left, P7-24)."""
        head = _git(lab["repo"], "rev-parse", "HEAD")
        for kind in ("revert", "retry"):
            r = lab["client"].get(f"/v2/device/r9/{kind}")
            assert r.status_code == 404 and "r9" in r.get_data(as_text=True), kind
            assert "op-confirm" not in r.get_data(as_text=True), kind
            # Its confirm pressed anyway: refused naming r9, and no commit lands.
            r = lab["client"].post(f"/v2/device/r9/{kind}/confirm", data={
                "list": LIST, "hash": "0" * 64, "sha": lab["a"][:12], "reason": "pressed"})
            assert r.status_code == 404 and "r9" in r.get_data(as_text=True), kind
        assert _git(lab["repo"], "rev-parse", "HEAD") == head, "nothing was committed"


class TestRetry:
    def _apply(self, lab, d, reason):
        data = _target(d)["select_data"]
        return _confirm(lab, "retry", {"list": data["list"], "hash": data["hash"],
                                       "reason": reason})

    def test_no_block_is_nothing_to_retry(self, lab):
        t = _target(_preview(lab, "retry"))
        assert not t["selectable"] and "nothing to retry" in t["why_not"]

    def test_a_block_that_no_longer_applies_is_not_offered(self, classify):
        lab = classify
        _note(lab, "no longer applies")
        t = _target(_preview(lab, "retry"))
        assert not t["selectable"] and "would authorise nothing" in t["why_not"]

    def test_a_standing_block_is_drawn_with_its_program_and_history(self, classify):
        lab = classify
        _note(lab, "blocking")
        d = _preview(lab, "retry")
        assert _target(d)["selectable"]
        target = d["preview"]["targets"][0]
        assert target["program"]["lines"] == FAILED
        ops = {o["name"]: o["value"] for o in target["operands"]}
        assert ops["retried before on this device"] == "never"
        assert ops["applies now"] == "blocking"

    @pytest.mark.parametrize("reason", ["", "ok", "retry the rolled-back change"])
    def test_a_reason_that_is_not_the_shape_of_one_is_refused(self, classify, reason):
        lab = classify
        _note(lab, "blocking")
        res = self._apply(lab, _preview(lab, "retry"), reason)
        assert res["targets"][0]["outcome"] == "refused" and "reason" in \
            res["targets"][0]["reason"]
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(lab["repo"], HOST) is not None

    def test_a_stated_reason_lifts_the_block_and_is_recorded(self, classify):
        lab = classify
        _note(lab, "blocking")
        res = self._apply(lab, _preview(lab, "retry"), "the link was down for maintenance")
        assert res["level"] == "success", res
        from modules.nsot import hostvars
        assert hostvars.rolled_back_note(lab["repo"], HOST) is None
        log = hostvars.retry_log(lab["repo"])
        assert [(e["device"], e["actor"], e["reason"]) for e in log] == [
            (HOST, TEST_PERSON, "the link was down for maintenance")]
        assert "stated reason, as testimony" in lab["result_html"]
        _note(lab, "blocking")
        ops = {o["name"]: o["value"] for o in
               _preview(lab, "retry")["preview"]["targets"][0]["operands"]}
        assert ops["retried before on this device"].startswith("1 time(s)")

    def test_a_block_that_changed_since_the_preview_is_refused(self, classify):
        lab = classify
        _note(lab, "blocking")
        d = _preview(lab, "retry")
        from modules.nsot import hostvars
        hostvars.record_rolled_back(lab["repo"], HOST, lab["b"], commands=FAILED + ["x"])
        res = self._apply(lab, d, "the link was down for maintenance")
        assert res["targets"][0]["outcome"] == "moved"

    def test_c213_an_unreadable_retry_log_refuses_and_keeps_the_block(self, classify):
        lab = classify
        _note(lab, "blocking")
        from modules.nsot import hostvars
        path = os.path.join(lab["repo"], hostvars.RETRY_LOG_REL)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write('[{"device": "r2", "reason": "an earlier retry"')    # torn
        d = _preview(lab, "retry")
        ops = {o["name"]: o["value"] for o in d["preview"]["targets"][0]["operands"]}
        assert ops["retried before on this device"].startswith("could not be read")
        res = self._apply(lab, d, "the link was down for maintenance")
        assert res["targets"][0]["outcome"] == "failed"
        assert "block stands" in res["targets"][0]["reason"]
        assert hostvars.rolled_back_note(lab["repo"], HOST) is not None
        kept = [f for f in os.listdir(os.path.dirname(path)) if ".corrupt-" in f]
        assert kept, "the damaged log is kept, never replaced by a one-entry list"


class TestOneClassifier:
    def test_the_list_and_the_screens_ask_the_same_function(self):
        import inspect

        import routes.templatize as T
        from modules.nsot import intent_ops
        assert "note_applicability(" in inspect.getsource(T.rolled_back_notes)
        assert "note_applicability" in inspect.getsource(intent_ops._applicability)


class TestC215ThePlanReadsItsOwnList:
    """`_artifact_for(list_name, …)` read the device row from the ACTIVE list,
    and a miss took `platform_for_device({})`: on probe-r1a's real repository
    the plan chose the IOS template for an IOS-XE device."""

    @pytest.fixture
    def plan(self, monkeypatch):
        import routes.deploy as rd
        from modules import device
        from modules.nsot import templates_repo

        rows = {"A": [{"hostname": HOST, "platform": "cisco_ios"}],
                "B": [{"hostname": HOST, "platform": "cisco_iosxe"}], "C": []}
        asked = []
        monkeypatch.setattr(rd, "_repo_for", lambda ln: "/nonexistent")
        monkeypatch.setattr(rd, "_captured_record", lambda repo, h: {"text": "hostname r2\n",
                                                                    "refused": ""})
        monkeypatch.setattr(device, "get_current_device_list", lambda: ("A", "a.csv"))
        monkeypatch.setattr(device, "load_saved_devices", lambda p=None: rows["A"])
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: rows[ln])

        def template_for(repo, h, platform):
            asked.append(platform)
            raise RuntimeError("stop here: the platform is what is measured")

        monkeypatch.setattr(templates_repo, "template_for_device", template_for)
        return rd, asked

    def test_a_plan_for_one_list_reads_that_lists_row(self, plan):
        rd, asked = plan
        with pytest.raises(RuntimeError):
            rd._artifact_for("B", HOST)
        assert asked == ["cisco_iosxe"], "list B's row, while list A is active"

    def test_a_device_the_list_does_not_hold_is_refused_never_defaulted(self, plan):
        rd, asked = plan
        built, err = rd._artifact_for("C", HOST)
        assert built is None and "not in C's inventory" in err
        assert asked == [], "no template was chosen for a device with no row"


class TestTheShippedClient:
    """v2's Revert and Retry cards (today's client, nmas_intent_ops.js's intentOpButton and
    revertCommitChooser, held these until it left with its routes at 7.8, 2026-10-17,
    P7-24)."""

    def test_a_retry_needs_a_reason_typed(self, classify):
        lab = classify
        _note(lab, "blocking")
        _preview(lab, "retry", reason="  ")
        assert "op-confirm" not in lab["preview_html"]
        _preview(lab, "retry", reason="the link was down")
        assert "op-confirm" in lab["preview_html"]

    def test_the_commit_chooser_escapes_and_marks_the_rolled_back_commit(self, lab):
        from modules.nsot import hostvars

        hostile = _edit(lab["repo"], lambda doc: doc.update(domain_name="hostile.example"),
                        "host_vars: <b>x</b>")
        hostvars.record_rolled_back(lab["repo"], HOST, lab["a"], commands=FAILED)
        _preview(lab, "revert", sha=lab["b"][:12])
        html = lab["preview_html"]
        chooser = html[html.index("<h3>Which change"):html.index("<h3>What will be committed")]
        assert hostile and "&lt;b&gt;x&lt;/b&gt;" in chooser and "<b>x" not in chooser
        (marked,) = [o for o in chooser.split("<option")[1:]
                     if "(the change a rollback undid)" in o]
        assert lab["a"][:12] in marked
        (chosen,) = [o for o in chooser.split("<option")[1:] if " selected" in o.split(">")[0]]
        assert lab["b"][:12] in chosen

    def test_the_device_page_offers_both(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # v2's device page's Actions menu (today's device page's two buttons until it left at
        # 7.8, P7-22); which of them it offers is tests/test_actions_menu_live.py's.
        menu = open(os.path.join(root, "templates", "v2", "_actions_menu.html"),
                    encoding="utf-8").read()
        assert "hx-get=\"{{ url_for('device_v2.revert'," in menu
        assert "hx-get=\"{{ url_for('device_v2.retry'," in menu
