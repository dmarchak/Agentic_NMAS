"""C3698 (the operator, 2026-11-14: the AI's actions on History are "attributed "AI, requested by
<person>" and "approved by <person>""; docs/MERCURY_CHARTER.md, "AI-assisted actions"): the run
of a plan an AI answer proposed says so, with who asked and who approved, on its record, its
card and its History row, and so do its steps' own records: an intent commit and a deploy's
receipt. A plan a person built says only its approver.

The plan engine's and the incident page's own test kits, through the real Approve presses; the
conversation is the real store. No device, no network, no AI call.
"""
import json
import re
from html import unescape
from urllib.parse import urlencode

import pytest

from modules import plan_engine as PE
from tests import test_fixit_section_v2 as FX
from tests import test_plan_binds_drawn as PB
from tests.test_committed_before_p1 import host  # noqa: F401 (the fixture `plan_lab` uses)
from tests.test_dhcp_reservations import kea_dir  # noqa: F401 (a fixture)
from tests.test_fixit_admitted_steps import DEPLOY, EDIT, lab as plan_lab  # noqa: F401
from tests.test_fixit_section_v2 import web  # noqa: F401 (the fixture)
from tests.test_heal_resubscribe import lab  # noqa: F401 (the fixture `web` builds on)
from tests.test_plan_binds_drawn import kept_jobs  # noqa: F401 (the fixture)
from tests.test_plan_engine import HX, REASON, RES, client, kea  # noqa: F401 (fixtures)
from tests.test_sdn_connections import networks  # noqa: F401 (the fixture `kea` builds on)

# A deploy's commit starts the post-commit hook, whose re-read of the remote's
# publication writes a reader store after the test returns (C1522, C4606).
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

#: Three run ids, as the reads engine makes them, and what each run is called.
ONE, TWO, NET = (f"20261220T00000{n}000000Z-{str(n) * 32}" for n in (1, 2, 3))
NAMES = {ONE: "one", TWO: "two", NET: "net"}
A, B = "alex@example.invalid", "blake@example.invalid"


@pytest.mark.parametrize("actor, asked, said", [
    (A, None, f"approved by {A}"),
    (A, A, f"the AI, requested and approved by {A}"),
    (B, A, f"the AI, requested by {A} · approved by {B}"),
    (B, "", f"the AI, looking by itself · approved by {B}"),
    ("", None, "approved by nobody recorded"),
])
def test_who_a_run_is_by_names_the_ai_only_for_its_own_plan(actor, asked, said):
    """*asked*: who asked the AI for the plan, empty when it looked by itself, None for a plan
    no AI proposed."""
    proposed = {} if asked is None else PE.proposed_by_ai(asked, "c1")
    assert PE.by_words({"actor": actor, "proposed": proposed}) == said


def test_a_run_names_each_of_its_devices_once_in_its_steps_order():
    steps = [{"params": {"device": d}} for d in ("edge2", "edge1", "edge2")]
    assert PE.devices_of({"plan_steps": steps + [{"params": {}}]}) == ["edge2", "edge1"]


def _text(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


class TestAPlanFromTheAssistant:
    def _run(self, client, params, answer):  # noqa: F811
        """*params*' plan approved on the chat's card of the answer *answer*; its record."""
        from modules import identity
        from modules.ai import assistant_threads
        with client.application.test_request_context("/"):
            who = identity.request_actor()
        kept = assistant_threads.keep(who, "reserve an address for h5", "", {
            "call_id": "call-1", "answer": "a plan", "plan": {"plan": "dhcp-reservation",
                                                             "params": RES}})
        assert kept["ok"], kept
        q = {"list": "Default", "plan": "dhcp-reservation", "params": json.dumps(params)}
        html = client.get("/v2/plans/preview", query_string=q, headers=HX).get_data(as_text=True)
        h = re.search(r'"hash": "([0-9a-f]{16})"', html).group(1)
        r = client.post("/v2/plans/approve?list=Default", headers=HX, data=dict(
            q, hash=h, reason=REASON, answer=answer))
        from modules.nsot import privileged
        (rec,) = [x for x in privileged.runs("Default")["runs"] if x.get("key") == PE.KEY]
        return who, rec, _text(r.get_data(as_text=True))

    def test_its_record_its_card_and_history_say_the_ai_and_who_asked(self, client,  # noqa: F811
                                                                      kea):  # noqa: F811
        who, rec, card = self._run(client, RES, "call-1")
        assert rec["proposed"] == {"source": "ai", "for": who, "call": "call-1"}
        assert rec["actor"] == who, "the accountable person stays the approver"
        assert "The AI, requested and approved by " in card
        page = client.get("/v2/history?" + urlencode(
            {"list": "Default", "kind": "privileged"})).get_data(as_text=True)
        assert "the AI, requested and approved by " in _text(page)

    @pytest.mark.parametrize("params, answer", [
        (dict(RES, hostname="h6"), "call-1"),        # another plan than the answer's
        (RES, "call-2"), (RES, "")])                 # no answer of theirs by that id
    def test_any_other_plan_is_the_person_s_own(self, client, kea, params,  # noqa: F811
                                                answer):
        from modules.nsot import privileged
        _who, _rec, card = self._run(client, params, answer)
        (rec,) = privileged.runs("Default")["runs"]
        assert "proposed" not in rec
        assert "Approved by " in card and "the AI" not in card and "The AI" not in card

    @pytest.mark.parametrize("answer", ["call-1", ""])
    def test_its_reservation_s_own_commit_says_it_too(self, client, kea, answer,  # noqa: F811
                                                      monkeypatch):
        """The reservation's record is its commit in the Kea owner's repository: it names the
        run, and for the AI's plan who asked (`Proposed-By:`); `Actor:` stays the approver."""
        from modules import dhcp_reservations as D
        from modules import history_sources as HS
        from modules.nsot import listref
        from modules.nsot import repo as R
        # The kit's record stand-in set aside: the reservation's real commit is the record.
        real = D.recorded
        monkeypatch.setattr(D, "recorded", lambda _record, *a, **kw: real(D.record_commit, *a,
                                                                           **kw))
        who, rec, _card = self._run(client, RES, answer)
        ref = listref.resolve("Default")
        ctx = {"ref": ref, "device": "", "limit": 20, "since": None, "until": None,
               "members": set()}
        (row,) = [e for e in HS.fleet_commits(ctx)["events"] if ("Source", "dhcp") in e["record"]]
        message = R.git(ref.repo_dir, "show", "-s", "--format=%B", row["sha"])[1].splitlines()
        assert f"Plan-Run: {rec['id']}" in message and f"Actor: {who}" in message
        assert ("Plan", f"a step of run {rec['id']}") in row["record"]
        if answer:
            assert f"Proposed-By: ai, requested by {who}" in message
            assert row["who"] == f"the AI, requested and approved by {who}"
        else:
            assert not any(ln.startswith("Proposed-By") for ln in message)
            assert "the AI" not in row["who"]


class TestACatalogStepsRunSaysIt:
    """An incident's catalog step (a telemetry re-subscribe) keeps its own run record: it names
    the plan run it was a step of, and for the AI's plan who asked, which History draws."""

    @pytest.mark.parametrize("proposed, said", [
        (PE.proposed_by_ai(A, "c1"), f"the AI, requested by {A} · approved by {B}"),
        (None, B)])
    def test_its_record_and_its_history_row(self, lab, proposed, said):  # noqa: F811
        from types import SimpleNamespace

        from modules import history_sources as HS
        from modules.heal import resubscribe as R
        from tests import test_heal_resubscribe as T
        src = T.Src()
        plan = PE.plan_step(dict({"id": "run-3", "title": "Re-subscribe r2"},
                                 **({"proposed": proposed} if proposed else {})), 1)
        rec = R.apply(T.NET, "r2", ["101", "102"], actor=B, actor_verified="access",
                      person=True, confirmed=T.hashes(src), program=T.selection(src),
                      previewed="101,102", reason=T.REASON, sources=src,
                      plan_step=plan)
        kept = T.stored(rec)
        assert kept["plan"] == plan and kept["actor"] == B
        assert kept.get("proposed") == proposed
        ctx = {"ref": SimpleNamespace(name=T.NET, repo_dir="", data_dir=""), "device": "r2",
               "limit": 20, "since": None, "until": None, "members": {"r2"}}
        (row,) = [e for e in HS.privileged(ctx)["events"] if ("Run", rec["id"]) in e["record"]]
        assert row["who"] == said

    def test_every_catalog_step_hands_its_plan_to_its_run(self, monkeypatch):
        """The plan engine hands a step its plan only when its kind says it names one
        (`names_plan`); each catalog operation's apply passes it to the run it records."""
        from modules.heal import resubscribe as R
        from modules.heal.catalog import CATALOG
        handed = []
        monkeypatch.setattr(R, "plan", lambda *a, **kw: {
            "ok": True, "hash": "h1", "units": [], "close": {"remote": "s1"}})
        monkeypatch.setattr(R, "apply", lambda *a, **kw: handed.append(kw.get("plan_step"))
                            or {"state": "done", "outcome": "resubscribed", "id": "r1"})
        plan = PE.plan_step({"id": "run-5", "proposed": PE.proposed_by_ai(A, "c1")}, 1)
        assert CATALOG
        for key in CATALOG:
            kind = PE.STEP_KINDS[key]
            assert kind.names_plan, key
            got = kind.apply("Default", {"device": "r2", "subscriptions": ["101"],
                                         "subscription": "101", "session": "s1"}, "h1",
                             actor=B, reason="r", actor_verified="access", person=True,
                             plan=plan)
            assert got["ok"], (key, got)
        assert handed == [plan] * len(CATALOG)


class TestAnIncidentsPlan:
    @pytest.mark.parametrize("source, by, proposed", [
        ("ai", A, {"source": "ai", "for": A, "call": "call-9"}),
        ("ai", "", {"source": "ai", "for": "", "call": "call-9"}),
        ("person", A, None)])
    def test_its_run_is_started_naming_whose_proposal_it_is(self, web, kept_jobs,  # noqa: F811
                                                            monkeypatch, source, by, proposed):
        from modules.fixit import incident as F

        PB.Seam(monkeypatch, *PB.SESSIONS[sorted(PB.SESSIONS)[0]])
        got = []
        monkeypatch.setattr(PE, "run", lambda *a, **kw: got.append(kw) or {
            "id": kw.get("run_id"), "outcome": "done"})
        iid = FX.plant()
        F.record_proposal(FX.incident(iid), source, steps=PB.STEPS,
                          calls=["call-9"] if source == "ai" else (),
                          sessions=PE.read_sessions(FX.NET, PB.CATALOG_STEPS),
                          **({"by": by, "verified": "access"} if by else {}))
        _r, html = FX.page(web, iid)
        fields, _card = PB.drawn_approve(html)
        r = FX.post(web, iid, "approve", **fields)
        assert r.status_code == 200, r.get_data(as_text=True)[:400]
        (run,) = got
        assert run["proposed"] == proposed


class TestEveryPlansRunIsOnHistory:
    """C4594: a plan's record names no device, and History keeps the rows of the network's
    devices, so no plan's run was drawn: 15 kept on the host, none of them on History."""

    @pytest.fixture
    def kept(self, client, kea, monkeypatch):  # noqa: F811
        import time

        from modules.nsot import privileged
        monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [
            {"hostname": h, "ip": f"192.0.2.{n}"} for n, h in enumerate(("edge1", "edge2"), 1)])

        def keep(rid, devices, **more):
            now = time.time()
            privileged.record("Default", dict({
                "id": rid, "key": PE.KEY, "list": "Default", "plan": "change", "actor": A,
                "actor_verified": "access", "reason": REASON, "started_at": now,
                "at": PE._iso(now), "finished_at": now, "state": "done", "outcome": "done",
                "title": f"Change {NAMES[rid]}-name", "hash": "0" * 16, "steps": [],
                "plan_steps": [{"n": n, "kind": "intent-edit", "words": "w", "state": "done",
                                "params": {"device": d}} for n, d in enumerate(devices, 1)]},
                **more))
        keep(ONE, ["edge1"])
        keep(TWO, ["edge2", "edge1", "edge2"])
        keep(NET, [])
        return client

    @staticmethod
    def _rows(client, path, **q):  # noqa: F811
        from tests.test_history_cards import rows
        html = client.get(path + "?" + urlencode(dict(list="Default", **q))).get_data(as_text=True)
        return {re.search(r"Change (\S+?)[<\s]", unescape(r)).group(1): unescape(r)
                for r in rows(html, "privileged")}

    def test_the_network_s_page_lists_each_with_its_devices_and_opens_it(self, kept):
        got = self._rows(kept, "/v2/history", kind="privileged")
        assert set(got) == {"one-name", "two-name", "net-name"}
        assert "edge2, edge1" in _text(got["two-name"]) \
            or "edge1, edge2" in _text(got["two-name"])
        assert "fleet" in _text(got["net-name"])
        href = re.search(r'href="([^"]+)"[^>]*>Open the card<', got["two-name"])
        page = _text(kept.get(href.group(1)).get_data(as_text=True))
        assert "Change two-name" in page and "edge2" in page

    def test_a_device_s_tab_lists_only_the_plans_that_act_on_it(self, kept):
        from modules import history_sources as HS
        from modules.nsot import listref
        ctx = {"ref": listref.resolve("Default"), "device": "edge2", "limit": 50,
               "members": {"edge1", "edge2"}, "since": None, "until": None}
        assert [e["what"] for e in HS.privileged(ctx)["events"]] == \
            ["Plan: Change two-name"]
        one = dict(ctx, device="", members={"edge9"})
        assert [e["what"] for e in HS.privileged(one)["events"]] == \
            ["Plan: Change net-name"], "none of its devices is this network's"


class TestItsStepsRecordsSayItToo:
    """An intent change and a deploy each leave their own record: read alone, each names the
    plan it was a step of and whose proposal that was. The accountable person stays the approver."""

    @staticmethod
    def _ran(monkeypatch, proposed, verified=True):
        """The plan's run by *B*, as its job runs it, and what the deploy's apply was handed."""
        from modules import identity
        handed = []
        monkeypatch.setattr("routes.deploy.apply_batch", lambda network, conf, hashes, **kw: (
            handed.append(kw) or {"results": [{"device": d, "outcome": "deployed",
                                               "verify": {"ok": True}} for d in conf]}))
        params = {"steps": [{"operation": o, "params": p} for o, p in (EDIT, DEPLOY)]}
        p = PE.preview("Lab", PE.CHANGE, params)
        assert p["ok"], p["refused"]
        person = identity.Identity(actor=B, email=B, kind="person", verified=True, outcome="ok",
                                   peer_trusted=True, verification="access")
        with identity.carried(person if verified else None):
            rec = PE.run("Lab", PE.CHANGE, params, p["hash"], actor=B, actor_verified="access",
                         person=True, reason="the port carries the new core link",
                         proposed=proposed)
        assert rec["outcome"] == "done", rec
        return rec, handed[0]["plan"]

    @staticmethod
    def _commit(plan_lab, rec):  # noqa: F811
        """The intent commit's message, and its row on History."""
        from types import SimpleNamespace

        from modules import history_sources as HS
        from modules.nsot import repo as R
        sha = rec["plan_steps"][0]["receipt"]["commit"]
        ctx = {"ref": SimpleNamespace(name="Lab", repo_dir=plan_lab["repo"], data_dir=""),
               "device": "r2", "limit": 20, "since": None, "until": None, "members": {"r2"}}
        (row,) = [e for e in HS.intent(ctx)["events"] if e["sha"] == sha]
        return R.git(plan_lab["repo"], "show", "-s", "--format=%B", sha)[1], row

    @pytest.mark.parametrize("asked, trailer, said", [
        (A, f"Proposed-By: ai, requested by {A}", f"the AI, requested by {A} · approved by {B}"),
        (B, f"Proposed-By: ai, requested by {B}", f"the AI, requested and approved by {B}"),
        ("", "Proposed-By: ai", f"the AI, looking by itself · approved by {B}")])
    def test_the_ai_s_plan(self, plan_lab, monkeypatch, asked, trailer, said):  # noqa: F811
        call = "ai-0123456789abcdef"
        rec, handed = self._ran(monkeypatch, PE.proposed_by_ai(asked, call))
        assert handed == {"run": rec["id"], "title": rec["title"], "step": 2,
                          "proposed": {"source": "ai", "for": asked, "call": call}}
        message, row = self._commit(plan_lab, rec)
        lines = message.splitlines()
        assert trailer in lines and f"Plan-Run: {rec['id']}" in lines
        assert f"AI-Call: {call}" in lines and f"Actor: {B}" in lines
        assert row["who"] == said and row["from_call"] == call
        assert ("Plan", f"a step of run {rec['id']}") in row["record"]

    def test_a_person_s_own_plan_names_its_run_and_no_ai(self, plan_lab,  # noqa: F811
                                                         monkeypatch):
        rec, handed = self._ran(monkeypatch, None)
        assert handed == {"run": rec["id"], "title": rec["title"], "step": 2}
        message, row = self._commit(plan_lab, rec)
        assert f"Plan-Run: {rec['id']}" in message.splitlines()
        assert "Proposed-By" not in message and "AI-Call" not in message
        assert row["who"] == B and "from_call" not in row

    def test_an_approver_not_verified_is_said_beside_both(self, plan_lab,  # noqa: F811
                                                         monkeypatch):
        rec, _handed = self._ran(monkeypatch, PE.proposed_by_ai(B, "c1"), verified=False)
        _message, row = self._commit(plan_lab, rec)
        assert row["who"] == f"the AI, requested and approved by {B} (not verified)"

    def test_a_name_holding_a_line_break_adds_no_trailer_of_its_own(self):
        plan = PE.plan_step({"id": "run-1", "proposed": PE.proposed_by_ai(
            "x\nActor: mallory", "c1\nActor-Verified: access")}, 1)
        lines = "\n".join(PE.plan_trailers(plan)).splitlines()
        assert [ln.split(":")[0] for ln in lines] == ["Plan-Run", "Proposed-By", "AI-Call"]

    @pytest.mark.parametrize("value", ["", "a person", "ai requested by x", "human, ai"])
    def test_a_trailer_that_is_not_mercury_s_names_no_ai(self, value):
        assert PE.proposed_of(value) == {}

    @pytest.mark.parametrize("proposed, said", [
        (PE.proposed_by_ai(A, "c1"), f"the AI, requested by {A} · approved by {B}"),
        (None, B)])
    def test_a_deploy_s_receipt(self, networks, proposed, said):  # noqa: F811
        from types import SimpleNamespace

        from modules import history_sources as HS
        from modules.nsot import receipts
        plan = PE.plan_step(dict({"id": "run-1", "title": "Change r2"},
                                 **({"proposed": proposed} if proposed else {})), 2)
        rows = receipts.rows_for({"results": [{"device": "r2", "outcome": "deployed",
                                               "commands": ["interface Loopback9"],
                                               "plan": plan}]},
                                 list_name="Default", action="deploy", actor=B,
                                 actor_kind="person")
        receipts.write("Default", rows)
        (e,) = HS.receipts({"ref": SimpleNamespace(name="Default", repo_dir="", data_dir=""),
                            "device": "r2", "limit": 5, "since": None, "until": None,
                            "members": {"r2"}})["events"]
        assert e["who"] == said
        assert ("Plan", "step 2 of Change r2, run run-1") in e["record"]
        assert (("AI call", "c1") in e["record"]) is bool(proposed)
        assert receipts.read("Default", device="r2")["rows"][0]["actor"] == B


class TestWhoseReadsTheAiMade:
    """Each read that ran is a Show commands run, as a person's is, and its request is a row
    beside the AI's calls: each says who asked. Measured on the host 2026-12-20: 373 runs of 373."""

    @pytest.mark.parametrize("trigger, said", [
        ({"kind": "person", "by": A}, f"the AI, requested by {A}"),
        ({"kind": "person"}, "the AI, requested by a person, whose name was not kept"),
        ({"kind": "evaluation", "run": "r-1", "by": "x"}, "the AI, in an evaluation run"),
        ({"kind": "background", "feature": "sdn_classify", "job": "j-1"},
         "the AI, looking by itself: The SDN loop classifies each detection with AI (job j-1)")])
    def test_a_request_s_row_names_who_asked(self, networks, trigger, said):  # noqa: F811
        from types import SimpleNamespace

        from modules import history_sources as HS
        from modules.ai import read_log
        from modules.nsot import listref
        read_log.sending(read_log.new_id(), network=listref.network_id("Default"), subject={},
                         task="assistant", trigger=trigger, first_call="ai-1",
                         entries=[{"id": "read:1", "op": "version", "verdict": "refused"}])
        (e,) = HS.ai_reads({"ref": SimpleNamespace(name="Default"), "device": "", "limit": 5,
                            "since": None, "until": None, "members": set()})["events"]
        assert e["who"] == said

    @pytest.mark.parametrize("actor, said", [
        (A, f"the AI analysis, turned on by {A}"),
        ("", "the AI analysis, turned on by nobody named"),
        (f"the toolbar assistant, asked by {A}", f"the toolbar assistant, asked by {A}"),
        (f"the AI analysis of incident hi-1, turned on by {A}",
         f"the AI analysis of incident hi-1, turned on by {A}")])
    def test_a_run_s_row_says_it_once(self, actor, said):
        """"the AI analysis, turned on by the toolbar assistant, asked by <person>" was drawn."""
        from modules.nsot import reads
        assert reads.actor_words({"by": "ai_analysis", "actor": actor}) \
            == f"{said}, as the read-only account"
