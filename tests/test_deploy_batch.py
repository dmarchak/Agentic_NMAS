"""Batch orchestration: drift, the circuit breaker, and full accounting.

Design point 5 requires that a multi-device deploy "never leaves a partial
batch unreported". A partial batch is acceptable *if* every device is accounted
for — which is also why mid-batch drift skips rather than aborts: aborting at
device four leaves three deployed and six untouched, exactly as mixed a state
as skipping one. Abort prevents further change; it restores nothing.

No test here opens a socket: ``deploy_one`` is injected.
"""

import hashlib
import modules.pipeline as _P  # the run's pre-change reader (C331)

import pytest

import os

from modules.nsot import deploy
from modules.nsot import manifest as M
from modules.nsot.deploy import (
    DEPLOYED, FAILED, REFUSED, SKIPPED_DRIFTED, SKIPPED_NOT_SELECTED, UNATTEMPTED,
    CircuitBreaker, plan_batch,
)
from modules.nsot.deploy import run_batch as _run_batch


def run_batch(plan, deploy_one, breaker=None, sequential=False):
    """These tests are about the batch, not its network: every batch here is the list "Lab"'s
    (P.8 step 4: a batch carries its list, and reads its worker count and breaker limit there)."""
    return _run_batch(plan, deploy_one, breaker, sequential, list_name="Lab")


class FakeArtifact:
    """Stands in for a RenderArtifact without building a real one."""

    def __init__(self, device, deployable=True, reasons=None):
        self.device = device
        self._deployable = deployable
        self.blocking_reasons = reasons or ([] if deployable else ["unmodelled lines"])

    @property
    def deployable(self):
        return self._deployable


def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


@pytest.fixture(autouse=True)
def sequential(monkeypatch):
    monkeypatch.setattr(deploy, "max_workers", lambda list_name: 1)


class TestPlanning:
    def test_matching_capture_is_planned(self):
        config = "hostname R1\n"
        plan = plan_batch([FakeArtifact("R1")], {"R1": _hash(config)}, {"R1": config})
        assert [e["artifact"].device for e in plan["to_deploy"]] == ["R1"]
        assert plan["skipped"] == []

    def test_drifted_device_is_skipped_not_aborted(self):
        plan = plan_batch([FakeArtifact("R1"), FakeArtifact("R2")],
                          {"R1": _hash("a"), "R2": _hash("b")},
                          {"R1": "a", "R2": "CHANGED"})
        assert [e["artifact"].device for e in plan["to_deploy"]] == ["R1"]
        drifted = plan["skipped"][0]
        assert drifted["device"] == "R2"
        assert drifted["outcome"] == SKIPPED_DRIFTED

    def test_drift_skip_carries_the_hashes_and_not_the_capture(self):
        """Register B1. This test used to pin the opposite ("so the operator
        gets one-click re-preview without another read"), and nothing ever
        read the field: it put a whole device config, secret lines included,
        on a JSON route. The two hashes are the diagnostic."""
        plan = plan_batch([FakeArtifact("R2")], {"R2": _hash("b")},
                          {"R2": "CHANGED"})
        entry = plan["skipped"][0]
        assert entry["confirmed_hash"] == _hash("b")
        assert entry["current_hash"] == _hash("CHANGED")
        assert "fresh_capture" not in entry
        assert "CHANGED" not in repr(entry)

    def test_non_deployable_is_refused(self):
        plan = plan_batch([FakeArtifact("R3", deployable=False)],
                          {"R3": _hash("c")}, {"R3": "c"})
        assert plan["to_deploy"] == []
        assert plan["skipped"][0]["outcome"] == REFUSED

    def test_unselected_device_is_recorded(self):
        plan = plan_batch([FakeArtifact("R4")], {}, {"R4": "d"})
        assert plan["skipped"][0]["outcome"] == SKIPPED_NOT_SELECTED

    def test_missing_fresh_capture_fails(self):
        plan = plan_batch([FakeArtifact("R5")], {"R5": _hash("e")}, {})
        assert plan["skipped"][0]["outcome"] == FAILED

    def test_a_skipped_device_never_ends_the_plan(self):
        """Lab 7 (b)'s mutation sample (2026-10-17): `continue` read as `break` after a device
        not selected, and after one with no fresh capture, survived every test, since each
        skip here was the batch's last device. A break would drop every device after it from
        BOTH lists: not deployed, and never said. Each device that follows is still decided."""
        artifacts = [FakeArtifact("R1"), FakeArtifact("R2"), FakeArtifact("R3"),
                     FakeArtifact("R4")]
        confirmed = {"R2": _hash("b"), "R3": _hash("c"), "R4": _hash("d")}
        fresh = {"R1": "a", "R2": "b", "R4": "CHANGED"}
        plan = plan_batch(artifacts, confirmed, fresh)
        assert [e["artifact"].device for e in plan["to_deploy"]] == ["R2"]
        assert [(s["device"], s["outcome"]) for s in plan["skipped"]] == [
            ("R1", SKIPPED_NOT_SELECTED), ("R3", FAILED), ("R4", SKIPPED_DRIFTED)]


class TestFullAccounting:
    def _plan(self, n=9, drifted=(), refused=()):
        artifacts, confirmed, fresh = [], {}, {}
        for i in range(1, n + 1):
            name = f"R{i}"
            artifacts.append(FakeArtifact(name, deployable=name not in refused))
            confirmed[name] = _hash(name)
            fresh[name] = "DRIFTED" if name in drifted else name
        return plan_batch(artifacts, confirmed, fresh)

    def test_every_device_appears_exactly_once(self):
        plan = self._plan(9, drifted={"R4"}, refused={"R7"})
        report = run_batch(plan, lambda e: {"device": e["artifact"].device,
                                            "outcome": DEPLOYED})
        devices = [r["device"] for r in report["results"]]
        assert sorted(devices) == sorted(f"R{i}" for i in range(1, 10))
        assert len(devices) == len(set(devices)), "a device appeared twice"

    def test_totals_add_up(self):
        plan = self._plan(9, drifted={"R4"}, refused={"R7"})
        report = run_batch(plan, lambda e: {"device": e["artifact"].device,
                                            "outcome": DEPLOYED})
        assert report["total"] == 9
        assert len(report["deployed"]) == 7
        assert report["by_outcome"][SKIPPED_DRIFTED] == ["R4"]
        assert report["by_outcome"][REFUSED] == ["R7"]

    def test_partial_batch_is_fully_reported(self):
        plan = self._plan(5)
        def _deploy(entry):
            device = entry["artifact"].device
            if device == "R3":
                return {"device": device, "outcome": FAILED, "stage": "deploy",
                        "reason": "push failed"}
            return {"device": device, "outcome": DEPLOYED}
        report = run_batch(plan, _deploy)
        assert len(report["results"]) == 5
        assert report["by_outcome"][FAILED] == ["R3"]
        assert len(report["deployed"]) == 4

    def test_results_are_sorted_for_stable_display(self):
        report = run_batch(self._plan(3),
                           lambda e: {"device": e["artifact"].device,
                                      "outcome": DEPLOYED})
        assert [r["device"] for r in report["results"]] == ["R1", "R2", "R3"]


class TestCircuitBreakerInBatch:
    def _plan(self, n):
        artifacts, confirmed, fresh = [], {}, {}
        for i in range(1, n + 1):
            artifacts.append(FakeArtifact(f"R{i}"))
            confirmed[f"R{i}"] = _hash(f"R{i}")
            fresh[f"R{i}"] = f"R{i}"
        return plan_batch(artifacts, confirmed, fresh)

    def test_verify_failures_trip_the_breaker(self):
        plan = self._plan(9)
        def _deploy(entry):
            return {"device": entry["artifact"].device, "outcome": FAILED,
                    "stage": "verify", "reason": "neighbours lost"}
        report = run_batch(plan, _deploy, CircuitBreaker(limit=2))
        assert report["breaker_tripped"] is True
        assert len(report["by_outcome"][FAILED]) == 2
        assert len(report["by_outcome"][UNATTEMPTED]) == 7

    def test_unattempted_devices_say_why(self):
        report = run_batch(self._plan(5),
                           lambda e: {"device": e["artifact"].device,
                                      "outcome": FAILED, "stage": "verify"},
                           CircuitBreaker(limit=2))
        unattempted = [r for r in report["results"] if r["outcome"] == UNATTEMPTED]
        assert len(unattempted) == 3
        assert all(r["reason"] == ("not attempted — stopped after 2 failed devices (the "
                                   "limit is 2), last on R2") for r in unattempted)

    def test_a_push_rejected_on_every_device_stops_at_the_limit(self):
        """C10: a command the image does not accept is rejected on every device. Counting
        only a verify that raised tried it, and rolled it back, on all nine."""
        calls = []

        def _deploy(entry):
            calls.append(entry["artifact"].device)
            return {"device": entry["artifact"].device, "outcome": FAILED, "stage": "push",
                    "reason": "% Invalid input detected", "rolled_back": True}
        report = run_batch(self._plan(9), _deploy, CircuitBreaker(limit=2))
        assert calls == ["R1", "R2"], calls
        assert report["breaker_tripped"] is True
        assert len(report["by_outcome"][UNATTEMPTED]) == 7

    def test_a_verify_that_did_not_pass_without_raising_counts(self):
        """C10: intent unmet ends `deployed` with verify not ok; it counts all the same."""
        calls = []

        def _deploy(entry):
            calls.append(entry["artifact"].device)
            return {"device": entry["artifact"].device, "outcome": DEPLOYED,
                    "verify": {"ok": False, "intent_unmet": ["ospf"]}}
        report = run_batch(self._plan(5), _deploy, CircuitBreaker(limit=2))
        assert calls == ["R1", "R2"], calls
        assert report["breaker_tripped"] is True

    def test_deployed_and_verified_devices_never_trip_it(self):
        report = run_batch(self._plan(5),
                           lambda e: {"device": e["artifact"].device, "outcome": DEPLOYED,
                                      "verify": {"ok": True}},
                           CircuitBreaker(limit=1))
        assert report["breaker_tripped"] is False
        assert len(report["by_outcome"][DEPLOYED]) == 5

    def test_drift_does_not_trip_it(self):
        """One drifted device means someone touched a box, not a systemic fault."""
        artifacts, confirmed, fresh = [], {}, {}
        for i in range(1, 6):
            artifacts.append(FakeArtifact(f"R{i}"))
            confirmed[f"R{i}"] = _hash(f"R{i}")
            fresh[f"R{i}"] = "DRIFTED"
        plan = plan_batch(artifacts, confirmed, fresh)
        report = run_batch(plan, lambda e: {"device": e["artifact"].device,
                                            "outcome": DEPLOYED},
                           CircuitBreaker(limit=2))
        assert report["breaker_tripped"] is False
        assert len(report["by_outcome"][SKIPPED_DRIFTED]) == 5

    def test_devices_before_the_trip_still_deploy(self):
        plan = self._plan(6)
        calls = []
        def _deploy(entry):
            device = entry["artifact"].device
            calls.append(device)
            if device in ("R1", "R2"):
                return {"device": device, "outcome": FAILED, "stage": "verify"}
            return {"device": device, "outcome": DEPLOYED}
        report = run_batch(plan, _deploy, CircuitBreaker(limit=2))
        assert calls == ["R1", "R2"], "devices were attempted after the breaker tripped"
        assert len(report["by_outcome"][UNATTEMPTED]) == 4


class TestConcurrency:
    def test_sequential_by_default(self, monkeypatch):
        monkeypatch.setattr(deploy, "max_workers", lambda list_name: 1)
        order = []
        artifacts = [FakeArtifact(f"R{i}") for i in range(1, 4)]
        confirmed = {a.device: _hash(a.device) for a in artifacts}
        fresh = {a.device: a.device for a in artifacts}
        plan = plan_batch(artifacts, confirmed, fresh)
        run_batch(plan, lambda e: order.append(e["artifact"].device) or
                  {"device": e["artifact"].device, "outcome": DEPLOYED})
        assert order == ["R1", "R2", "R3"]

    def test_parallel_still_accounts_for_everyone(self, monkeypatch):
        monkeypatch.setattr(deploy, "max_workers", lambda list_name: 4)
        artifacts = [FakeArtifact(f"R{i}") for i in range(1, 10)]
        confirmed = {a.device: _hash(a.device) for a in artifacts}
        fresh = {a.device: a.device for a in artifacts}
        plan = plan_batch(artifacts, confirmed, fresh)
        report = run_batch(plan, lambda e: {"device": e["artifact"].device,
                                            "outcome": DEPLOYED})
        assert report["total"] == 9
        assert report["workers"] == 4


class TestEveryPushedLineIsAttributed:
    """Merge-only pushes every line the render has and the device lacks.

    Not only the line the operator changed. If anyone touched the device since
    the capture, or an earlier intent edit was never deployed, those lines ride
    along in the same push. Merge-only is the right safety property; this is
    its cost, and the cost has to be visible *before* the confirm, not
    discovered in the pushed-command list afterwards.
    """

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 50,
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(list_dir))
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        return repo, hostvars, R

    def _commit(self, R, repo, hostvars, doc, subject):
        hostvars.write_committed_text(repo, "s1", doc)
        R.save_host_vars("Lab", ["s1"], message=f"host_vars: s1 {subject}", source="test")

    def test_the_previous_intent_is_recoverable(self, lab):
        repo, hostvars, R = lab
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 1500\n", "initial")
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 9000\n", "jumbo frames")

        change = hostvars.intent_change(repo, "s1")
        assert change["subject"] == "host_vars: s1 jumbo frames"
        assert change["previous_sha"]
        assert "9000" in change["diff"] and "1500" in change["diff"]

        previous = hostvars.committed_at(repo, "s1", change["previous_sha"])
        assert previous["mtu"] == 1500

    def test_intent_commits_are_listed_newest_first(self, lab):
        repo, hostvars, R = lab
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 1500\n", "initial")
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 9000\n", "jumbo frames")

        commits = hostvars.intent_commits(repo, "s1")
        assert [c["subject"] for c in commits] == [
            "host_vars: s1 jumbo frames", "host_vars: s1 initial"]

    def test_a_commit_with_no_trailers_is_read_as_the_newest_and_the_oldest(self, lab):
        """C1962: an intent commit made outside `repo.commit()` (no Actor:, no Source:) is still
        a commit: read alone (`limit=1`, as the pipeline and the paired deploy read it) and as
        the last of a window, never dropped because its empty trailers were stripped."""
        repo, hostvars, R = lab
        hostvars.write_committed_text(repo, "s1", "hostname: s1\nmtu: 1500\n")
        R.git(repo, "add", "host_vars/s1.yml")
        assert R.git(repo, "commit", "-q", "-m", "host_vars: s1 by hand")[0] == 0
        newest = hostvars.intent_commits(repo, "s1", limit=1)
        assert [(c["subject"], c["actor"], c["source"]) for c in newest] == [
            ("host_vars: s1 by hand", "", "")]
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 9000\n", "jumbo frames")
        both = hostvars.intent_commits(repo, "s1")
        assert [(c["subject"], c["source"]) for c in both] == [
            ("host_vars: s1 jumbo frames", "test"), ("host_vars: s1 by hand", "")]

    def test_a_device_with_no_intent_has_no_history(self, lab):
        repo, hostvars, _R = lab
        assert hostvars.intent_commits(repo, "nosuchdevice") == []
        assert hostvars.intent_change(repo, "nosuchdevice")["sha"] == ""

    def test_the_first_intent_commit_claims_no_attribution(self, lab):
        """Nothing to compare against, so nothing may be called the operator's."""
        from routes.deploy import _attribute_additions

        repo, hostvars, R = lab
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 1500\n", "initial")

        class _Art:
            platform = "cisco_ios"
            template = "cisco_ios/base.j2"

        result = _attribute_additions(repo, "s1", _Art(), "hostname s1\n",
                                      [" mtu 1500"])
        assert result["from_this_edit"] == []
        assert result["pre_existing"] == [" mtu 1500"]
        assert result["attributable"] is False
        assert "no earlier render" in result["note"]

    def test_an_unreadable_previous_intent_is_reported_not_assumed(self, lab):
        from routes.deploy import _attribute_additions

        repo, hostvars, R = lab
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 1500\n", "initial")
        self._commit(R, repo, hostvars, "hostname: s1\nmtu: 9000\n", "jumbo")

        class _Art:
            platform = "cisco_ios"
            template = "cisco_ios/nonexistent-template.j2"

        result = _attribute_additions(repo, "s1", _Art(), "hostname s1\n",
                                      [" mtu 9000"])
        assert result["attributable"] is False
        assert result["note"]


class TestApplyRefusesAChangedProgram:
    """Recomputed at apply, compared, refused on mismatch.

    The check lives at apply because that is where it can still prevent
    something. A hash the client sends back proves only what the client saw;
    the server recomputes from current state and compares.
    """

    def test_a_matching_program_is_not_refused(self):
        from modules.nsot.deploy import command_fingerprint, merge_commands
        intended = "interface GigabitEthernet0/1\n description x\n"
        running = "interface GigabitEthernet0/1\n"
        confirmed = command_fingerprint(merge_commands(intended, running))
        now = command_fingerprint(merge_commands(intended, running))
        assert now == confirmed

    def test_an_intent_change_between_confirm_and_apply_is_caught(self):
        from modules.nsot.deploy import command_fingerprint, merge_commands
        running = "interface GigabitEthernet0/1\n"
        confirmed = command_fingerprint(
            merge_commands("interface GigabitEthernet0/1\n description x\n", running))
        now = command_fingerprint(
            merge_commands("interface GigabitEthernet0/1\n description y\n", running))
        assert now != confirmed

    def test_a_device_change_between_confirm_and_apply_is_caught(self):
        """Someone configures the device after the preview and before the push."""
        from modules.nsot.deploy import command_fingerprint, merge_commands
        intended = ("interface GigabitEthernet0/1\n description x\n mtu 9000\n")
        confirmed = command_fingerprint(
            merge_commands(intended, "interface GigabitEthernet0/1\n"))
        now = command_fingerprint(
            merge_commands(intended,
                           "interface GigabitEthernet0/1\n description x\n"))
        assert now != confirmed


class TestTheApplyRecomputesFromWhatItWasGiven:
    """Lab 7 (b), the second sample: `apply_batch` (THE apply every v2 confirm's job runs)
    recomputes each device's program from the list it was GIVEN, that device's own capture and
    its own inventory row, and a device it cannot build is refused alone: every device after it
    is still decided. The suite's labs answer every list with one folder, so passing no list,
    no capture or no row survived them all, as did `break` for `continue` after a device that
    could not be built (that device was always the last). Here the cores the apply hands its
    inputs to are recorded; the hash comparison, the plan and the batch are the real ones."""

    LIST = "Other"
    CAPTURE = "hostname R1\ninterface GigabitEthernet1\n"
    PROGRAM = ["interface GigabitEthernet1", " description uplink", "exit"]

    @pytest.fixture
    def seen(self, monkeypatch):
        import routes.deploy as rd
        from modules.nsot import device_ops
        seen = {"artifact_for": [], "scoped": [], "program": [], "sent": []}
        row = {"hostname": "R1", "ip": "192.0.2.41", "role": "router"}

        def artifact_for(list_name, hostname):
            seen["artifact_for"].append((list_name, hostname))
            if hostname == "R0":
                return None, "no golden config for this device"
            art = FakeArtifact(hostname)
            art.platform = "cisco_iosxe"
            return (art, self.CAPTURE, dict(row)), ""

        def scoped(scope, list_name, hostname, artifact, intended, captured, device):
            seen["scoped"].append((list_name, hostname, captured, device))
            return {"config": intended}

        def program(intended, captured, selected, device, platform):
            seen["program"].append((captured, device, platform))
            return {"refused": [], "recreate": {"refused": []}, "commands": list(self.PROGRAM),
                    "keys": [], "ids": []}

        def deploy_one(entry, list_name, rows, authorise, **kw):
            seen["sent"].append(entry["artifact"].device)
            return {"device": entry["artifact"].device, "outcome": DEPLOYED,
                    "verify": {"ok": True}}

        monkeypatch.setattr(rd, "_artifact_for", artifact_for)
        monkeypatch.setattr(rd, "_scoped", scoped)
        monkeypatch.setattr(rd, "_program", program)
        monkeypatch.setattr(rd, "_effects_and_declared", lambda *a, **k: (None, [], []))
        monkeypatch.setattr(rd, "_deploy_one", deploy_one)
        monkeypatch.setattr(rd, "_pending_receipts", lambda *a, **k: (lambda r: r, []))
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        monkeypatch.setattr(rd, "_write_receipts", lambda *a, **k: {})
        monkeypatch.setattr(deploy, "prepare_device", lambda artifact: {"config": "intent"})
        monkeypatch.setattr(device_ops, "acquire_many",
                            lambda list_name, hosts, op, actor: (set(hosts), []))
        monkeypatch.setattr(device_ops, "release_many", lambda list_name, hosts: None)
        seen["row"] = row
        return seen

    def _apply(self, devices, **kw):
        from modules.nsot.deploy import command_fingerprint
        from routes.deploy import apply_batch
        confirmed = command_fingerprint(self.PROGRAM, [], [], [])
        return apply_batch(self.LIST, {d: _hash(self.CAPTURE) for d in devices},
                           {d: confirmed for d in devices}, scope="profile",
                           actor="a person", actor_kind="person", **kw)

    def test_a_plan_s_step_names_its_plan_on_every_receipt(self, seen, monkeypatch):
        """C3698: before the row is written, so a receipt pending its commit names it too."""
        import routes.deploy as rd
        from modules.nsot import receipts
        written = []
        monkeypatch.setattr(rd, "_pending_receipts", lambda *a, **k: (
            lambda r: written.append(dict(r)) or r, []))
        plan = {"run": "run-1", "title": "Set it", "step": 2,
                "proposed": {"source": "ai", "for": "a person", "call": "ai-1"}}
        self._apply(["R1", "R2"], plan=plan)
        assert [r["plan"] for r in written] == [plan, plan]
        rows = receipts.rows_for({"results": written}, list_name=self.LIST, action="deploy",
                                 actor="a person", actor_kind="person")
        assert [r["plan"] for r in rows] == [plan, plan]
        written.clear()
        self._apply(["R1"])
        assert "plan" not in written[0]

    def test_each_device_is_recomputed_from_its_list_capture_and_row(self, seen):
        report = self._apply(["R1"])
        assert seen["artifact_for"] == [(self.LIST, "R1")]
        assert seen["scoped"] == [(self.LIST, "R1", self.CAPTURE, seen["row"])]
        assert seen["program"] == [(self.CAPTURE, seen["row"], "cisco_iosxe")]
        assert seen["sent"] == ["R1"], report

    def test_a_device_that_cannot_be_built_is_refused_alone(self, seen):
        report = self._apply(["R0", "R1"])
        assert seen["artifact_for"] == [(self.LIST, "R0"), (self.LIST, "R1")]
        assert seen["sent"] == ["R1"], report
        refused = [r for r in report["results"] if r["device"] == "R0"]
        assert refused and refused[0]["outcome"] == "refused"
        assert "could not be built at apply: no golden config" in refused[0]["reason"]


class TestRolledBackIntentBlocksAReplan:
    """Rollback restores the device. It says nothing about the intent.

    Without a note, the intent still asserts the change should be there, so the
    next plan computes the same diff and offers to push exactly what just
    failed verification. The tool would loop, confidently, and every attempt
    would look like a fresh proposal rather than a repeat.
    """

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 50,
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        hostvars.write_committed_text(repo, "s4", "hostname: s4\nmtu: 1500\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 initial", source="test")
        hostvars.write_committed_text(repo, "s4", "hostname: s4\nmtu: 9000\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 jumbo", source="test")
        return repo, hostvars

    def test_a_note_is_recorded_against_the_current_intent(self, lab):
        repo, hv = lab
        current = hv.intent_commits(repo, "s4")[0]["sha"]
        hv.record_rolled_back(repo, "s4", current, reason="verify failed")

        note = hv.rolled_back_note(repo, "s4")
        assert note["intent_commit"] == current
        assert note["reason"] == "verify failed"

    def test_the_note_blocks_deployability(self, lab):
        from modules.nsot.render_artifact import build_artifact
        repo, hv = lab
        current = hv.intent_commits(repo, "s4")[0]["sha"]
        note = hv.record_rolled_back(repo, "s4", current, reason="verify failed")

        art = build_artifact("s1", _config_text(), "cisco_ios",
                             template="cisco_ios/base.j2",
                             template_approved=True, rolled_back=note)
        assert art.deployable is False
        assert any("rolled back" in r for r in art.blocking_reasons)

    def test_the_reason_says_what_to_do(self, lab):
        from modules.nsot.render_artifact import build_artifact
        repo, hv = lab
        note = hv.record_rolled_back(repo, "s4", "abc123", reason="verify failed")
        art = build_artifact("s1", _config_text(), "cisco_ios",
                             template="cisco_ios/base.j2",
                             template_approved=True, rolled_back=note)
        reason = next(r for r in art.blocking_reasons if "rolled back" in r)
        assert "revert the intent" in reason

    def test_a_different_program_expires_the_note(self, lab):
        """Self-expiring on the PROGRAM, not on an edit.

        This test asserted the opposite until the program key replaced the
        commit-sha key: editing the intent used to clear the block, which is
        wrong whenever the edit leaves the failing change in place.
        """
        repo, hv = lab
        current = hv.intent_commits(repo, "s4")[0]["sha"]
        pushed = ["interface GigabitEthernet0/1", " shutdown", "exit"]
        hv.record_rolled_back(repo, "s4", current, reason="verify failed",
                              commands=pushed)

        assert hv.rolled_back_note(repo, "s4", pushed) is not None

        from modules.nsot import repo as R
        hv.write_committed_text(repo, "s4", "hostname: s4\nmtu: 1600\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 try again", source="test")

        # An edit alone changes nothing; a different program does.
        assert hv.rolled_back_note(repo, "s4", pushed) is not None
        assert hv.rolled_back_note(repo, "s4", []) is None


class TestTheBlockIsContainmentNotEquality:
    """Three keys were tried, and each lifts the block while the failing change
    is still in intent:

    * intent **commit sha** — any later commit clears it
    * **content hash** of the host_vars document — any edit clears it
    * program **equality** — an edit that adds its own sent line makes the
      program different, so the failed ``shutdown`` goes out bundled with it

    The third is the subtle one, and the test that should have caught it passed
    for the wrong reason: it supplied the failed program by hand instead of
    deriving it, so the program never grew.

    Containment is the answer: block while the failed lines are still among the
    lines that would be sent.
    """

    FAILED = ["interface GigabitEthernet0/1", " shutdown", "exit"]
    BUNDLED = ["interface GigabitEthernet0/1", " shutdown", "exit",
               "interface GigabitEthernet0/2", " description uplink", "exit"]
    OTHER_ONLY = ["interface GigabitEthernet0/2", " description uplink", "exit"]

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 50,
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        hostvars.write_committed_text(repo, "s4", "hostname: s4\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 shut Gi0/1", source="test")
        note = hostvars.record_rolled_back(
            repo, "s4", hostvars.intent_commits(repo, "s4")[0]["sha"],
            reason="verify failed: intf_up 7->6", commands=self.FAILED)
        return repo, hostvars, R, note

    # (a) ------------------------------------------------------------------
    def test_an_unrelated_edit_that_adds_a_sent_line_stays_blocked(self, lab):
        """The bundled case: a DIFFERENT program that still sends the failure."""
        repo, hv, _R, _note = lab
        assert hv.rolled_back_note(repo, "s4", self.BUNDLED) is not None, (
            "an unrelated edit bundled the rolled-back change back out")

    def test_the_bundled_program_really_is_different(self, lab):
        """Guards the test above from passing for the reason the old one did."""
        from modules.nsot.deploy import command_fingerprint
        assert command_fingerprint(self.BUNDLED) != command_fingerprint(self.FAILED)

    # (b) ------------------------------------------------------------------
    def test_removing_the_failed_line_lifts_it_even_with_other_edits(self, lab):
        repo, hv, _R, _note = lab
        assert hv.rolled_back_note(repo, "s4", self.OTHER_ONLY) is None

    def test_an_empty_program_lifts_it(self, lab):
        repo, hv, _R, _note = lab
        assert hv.rolled_back_note(repo, "s4", []) is None

    def test_the_same_program_stays_blocked(self, lab):
        repo, hv, _R, _note = lab
        assert hv.rolled_back_note(repo, "s4", self.FAILED) is not None

    def test_reordering_does_not_lift_it(self, lab):
        """Order-insensitive: the same lines under the same headers."""
        repo, hv, _R, _note = lab
        reordered = ["interface GigabitEthernet0/2", " description uplink", "exit",
                     "interface GigabitEthernet0/1", " shutdown", "exit"]
        assert hv.rolled_back_note(repo, "s4", reordered) is not None

    def test_the_same_text_under_a_different_header_is_not_the_same_line(self, lab):
        """`shutdown` on Gi0/2 is not the `shutdown` that failed on Gi0/1."""
        repo, hv, _R, _note = lab
        elsewhere = ["interface GigabitEthernet0/2", " shutdown", "exit"]
        assert hv.rolled_back_note(repo, "s4", elsewhere) is None

    # (c) ------------------------------------------------------------------
    def test_an_explicit_retry_lifts_the_block(self, lab):
        repo, hv, _R, _note = lab
        result = hv.authorise_retry(repo, "s4", actor="operator",
                                    reason="link confirmed unused")
        assert result["ok"] is True
        assert hv.rolled_back_note(repo, "s4", self.FAILED) is None

    def test_the_retry_is_recorded(self, lab):
        repo, hv, _R, _note = lab
        hv.authorise_retry(repo, "s4", actor="operator", reason="link confirmed unused")
        entries = hv.retry_log(repo)
        assert len(entries) == 1
        assert entries[0]["device"] == "s4"
        assert entries[0]["actor"] == "operator"
        assert entries[0]["reason"] == "link confirmed unused"
        assert entries[0]["note"]["commands"] == self.FAILED

    def test_retrying_a_device_with_no_note_is_refused(self, lab):
        repo, hv, _R, _note = lab
        assert hv.authorise_retry(repo, "s9", reason="x")["ok"] is False

    def test_a_legacy_note_without_a_program_falls_back_to_the_sha(self, lab):
        import json
        repo, hv, R, _note = lab

        path = hv._rolled_back_path(repo)
        data = json.load(open(path, encoding="utf-8"))
        data["s4"].pop("commands")
        json.dump(data, open(path, "w", encoding="utf-8"), indent=2)

        assert hv.rolled_back_note(repo, "s4", self.FAILED) is not None
        hv.write_committed_text(repo, "s4", "hostname: s4\nmtu: 9000\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 edit", source="test")
        assert hv.rolled_back_note(repo, "s4", self.FAILED) is None


class TestRevertUndoesOneCommitNotASnapshot:
    """Restoring the previous snapshot is the obvious implementation, and it is
    wrong as soon as the commit to undo is not at HEAD.

    With ``A`` shutdown Gi0/1 (rolled back) then ``B`` describe Gi0/2
    (unrelated), "restore the previous committed intent" either restores ``A``
    — which still contains the shutdown — or walks back past it and silently
    discards ``B``. Neither is a revert of ``A``.

    Every revert test written before this had the rolled-back commit at HEAD,
    so none of them could see it.
    """

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 50,
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        return repo, hostvars, R

    def _doc(self, gi01_shutdown=False, gi02_description=""):
        import yaml
        return yaml.safe_dump({
            "hostname": "s4",
            "interfaces": [
                {"name": "GigabitEthernet0/1", "shutdown": gi01_shutdown},
                {"name": "GigabitEthernet0/2", "description": gi02_description},
            ],
        }, sort_keys=True)

    @staticmethod
    def _revert(hv, repo, sha=""):
        """What Revert intent's apply writes (`intent_ops.revert_apply`): `plan_revert`'s
        document, written whole; a refused plan, a conflict among them, writes nothing (C2196:
        the one write path, the dead `revert_intent_change` removed)."""
        plan = hv.plan_revert(repo, "s4", sha)
        if plan.get("ok"):
            hv.write_committed(repo, plan["document"])
        return plan

    def _commit(self, repo, hv, R, doc, subject):
        hv.write_committed_text(repo, "s4", doc)
        R.save_host_vars("Lab", ["s4"], message=f"host_vars: s4 {subject}", source="test")

    # (a) ------------------------------------------------------------------
    def test_the_rolled_back_commit_at_head_is_reverted(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")

        outcome = self._revert(hv, repo)
        assert outcome["ok"] is True
        # The function writes; its route commits, and intent is read from
        # HEAD (C104), so the test commits the way the route does.
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 revert", source="test")

        current = hv.read_committed(repo, "s4")
        gi01 = next(i for i in current["interfaces"] if i["name"].endswith("0/1"))
        assert gi01["shutdown"] is False

    # (b) ------------------------------------------------------------------
    def test_an_unrelated_commit_on_top_is_kept(self, lab):
        """A undone, B kept — the case a snapshot restore cannot express."""
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")
        a_sha = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R,
                     self._doc(gi01_shutdown=True, gi02_description="uplink"),
                     "describe Gi0/2")

        outcome = self._revert(hv, repo, a_sha)
        assert outcome["ok"] is True
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 revert", source="test")

        current = hv.read_committed(repo, "s4")
        gi01 = next(i for i in current["interfaces"] if i["name"].endswith("0/1"))
        gi02 = next(i for i in current["interfaces"] if i["name"].endswith("0/2"))
        assert gi01["shutdown"] is False, "the rolled-back change was not undone"
        assert gi02["description"] == "uplink", "the unrelated edit was discarded"

    def test_it_names_what_it_reverted(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")
        a_sha = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R,
                     self._doc(gi01_shutdown=True, gi02_description="uplink"),
                     "describe Gi0/2")

        outcome = self._revert(hv, repo, a_sha)
        assert outcome["reverted_paths"] == [
            "interfaces.GigabitEthernet0/1.shutdown"]
        assert len(outcome["kept_later_commits"]) == 1

    # (c) ------------------------------------------------------------------
    def test_a_conflicting_later_edit_is_refused(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")
        a_sha = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R, self._doc(gi01_shutdown=False), "unshut by hand")

        plan = self._revert(hv, repo, a_sha)
        assert plan["conflict"] is True, plan
        assert "GigabitEthernet0/1.shutdown" in plan["error"]

    def test_the_conflict_says_what_to_do(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")
        a_sha = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R, self._doc(gi01_shutdown=False), "unshut")

        plan = self._revert(hv, repo, a_sha)
        assert plan["conflict"] is True, plan
        assert "make that edit explicitly" in plan["error"]

    def test_a_conflict_writes_nothing(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut")
        a_sha = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R, self._doc(gi01_shutdown=False), "unshut")
        before = hv.read_committed(repo, "s4")

        refused = self._revert(hv, repo, a_sha)
        assert refused["conflict"] is True, refused
        assert hv.read_committed(repo, "s4") == before

    def test_the_first_intent_commit_cannot_be_reverted(self, lab):
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        outcome = self._revert(hv, repo)
        assert outcome["ok"] is False
        assert "first intent commit" in outcome["error"]

    # (d) C2194: a removed or added list item, and a removed or added block -----------------
    def _yaml(self, **doc):
        import yaml
        return yaml.safe_dump(dict({"hostname": "s4"}, **doc), sort_keys=True)

    def _reverted(self, repo, hv, R, *docs, sha_of=-1):
        """Commit each of *docs* in turn, revert the one at *sha_of* (counted from the first
        doc), commit the revert as its route does, and return the intent read back."""
        shas = []
        for n, doc in enumerate(docs):
            self._commit(repo, hv, R, doc, f"step {n}")
            shas.append(hv.intent_commits(repo, "s4")[0]["sha"])
        outcome = self._revert(hv, repo, shas[sha_of])
        assert outcome["ok"] is True, outcome
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 revert", source="test")
        return hv.read_committed(repo, "s4"), outcome

    @pytest.mark.parametrize("emptied", [{"vlans": []}, {}])
    def test_reverting_the_removal_of_the_only_named_vlan_puts_it_back(self, lab, emptied):
        """r2's case: its only named VLAN taken off, the list left empty or the key gone."""
        repo, hv, R = lab
        guests = {"id": "40", "name": "GUESTS"}
        got, outcome = self._reverted(repo, hv, R, self._yaml(vlans=[guests]),
                                      self._yaml(**emptied))
        assert got["vlans"] == [guests]
        assert outcome["reverted_paths"] == ["vlans.GUESTS"]

    def test_reverting_one_removed_interface_puts_it_back_where_it_stood(self, lab):
        repo, hv, R = lab
        ports = [{"name": f"GigabitEthernet0/{n}", "description": f"port {n}"} for n in (1, 2, 3)]
        got, _ = self._reverted(
            repo, hv, R, self._yaml(interfaces=ports),
            self._yaml(interfaces=[ports[0], ports[2]]),
            self._yaml(interfaces=[ports[0], dict(ports[2], description="uplink")]),
            sha_of=1)
        assert got["interfaces"] == [ports[0], ports[1], dict(ports[2], description="uplink")]

    def test_reverting_an_added_interface_takes_it_off_whole(self, lab):
        repo, hv, R = lab
        one = {"name": "GigabitEthernet0/1", "shutdown": False}
        two = {"name": "GigabitEthernet0/2", "description": "new", "shutdown": True}
        got, outcome = self._reverted(repo, hv, R, self._yaml(interfaces=[one]),
                                      self._yaml(interfaces=[one, two]))
        assert got["interfaces"] == [one]
        assert outcome["reverted_paths"] == ["interfaces.GigabitEthernet0/2"]

    def test_reverting_a_block_removed_whole_puts_it_back(self, lab):
        repo, hv, R = lab
        ntp = {"servers": ["192.0.2.1", "2001:db8::1"], "source": "Loopback0"}
        got, _ = self._reverted(repo, hv, R, self._yaml(ntp=ntp), self._yaml())
        assert got["ntp"] == ntp

    def test_reverting_an_added_block_leaves_no_empty_one_behind(self, lab):
        repo, hv, R = lab
        got, _ = self._reverted(repo, hv, R, self._yaml(),
                                self._yaml(ntp={"source": "Loopback0", "auth": {"key": 1}}))
        assert "ntp" not in got

    def test_an_item_re_added_or_edited_since_is_a_conflict_naming_it(self, lab):
        repo, hv, R = lab
        guests = {"id": "40", "name": "GUESTS"}
        self._commit(repo, hv, R, self._yaml(vlans=[guests]), "baseline")
        self._commit(repo, hv, R, self._yaml(vlans=[]), "take GUESTS off")
        removal = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R, self._yaml(vlans=[dict(guests, id="41")]), "GUESTS again")
        again = self._revert(hv, repo, removal)
        assert again["conflict"] is True, again
        assert "vlans.GUESTS" in again["error"]
        self._commit(repo, hv, R, self._yaml(vlans=[guests, {"id": "50", "name": "LAB"}]),
                     "LAB added")
        added = hv.intent_commits(repo, "s4")[0]["sha"]
        self._commit(repo, hv, R, self._yaml(vlans=[guests, {"id": "51", "name": "LAB"}]),
                     "LAB edited")
        edited = self._revert(hv, repo, added)
        assert edited["conflict"] is True, edited
        assert "vlans.LAB" in edited["error"]

    def test_the_revert_is_a_forward_commit(self, lab):
        from modules.nsot import repo as R2
        repo, hv, R = lab
        self._commit(repo, hv, R, self._doc(), "baseline")
        self._commit(repo, hv, R, self._doc(gi01_shutdown=True), "shut Gi0/1")

        self._revert(hv, repo)
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 revert", source="test")

        assert len(hv.intent_commits(repo, "s4")) == 3


def _config_text():
    """A real fleet config, for artifacts that only need to render."""
    import os
    fleet = os.path.join(os.path.dirname(__file__), "fixtures", "configs", "fleet")
    with open(os.path.join(fleet, "s1.cfg"), encoding="utf-8") as fh:
        return fh.read()


class TestARejectedCommandFailsCapturesAndRollsBack:
    """3B's premise, confirmed on a mocked transport before any device sees it.

    Netmiko does not treat ``% Invalid input detected`` as an error by default,
    so before ``error_pattern`` a cleanly rejected line returned normally: the
    push logged success, verify passed because nothing had changed and
    therefore nothing had broken, and stage 8.5 committed a golden that
    correctly recorded a device which was never configured.

    This asserts the whole chain for each pattern — detection, failure-state
    capture, and rollback — rather than only that the exception is raised.
    """

    REJECTIONS = [
        "% Invalid input detected at '^' marker.",
        "% Incomplete command.",
        '% Ambiguous command: "des"',
        "% Unrecognized host or address.",
    ]

    PUSHED = ["interface GigabitEthernet0/1", " description x", "exit"]

    def _ctx(self):
        import threading
        from modules.pipeline import PipelineContext

        ctx = PipelineContext(
            config_type="template", device_ips=["10.0.0.1"],
            params={}, ip_params_map={},
            selected_devices=[{"ip": "10.0.0.1", "hostname": "s4"}],
            connections_pool={},
            pool_lock=threading.Lock(), config_id="tpl-s4",
            settle_sleep=lambda _s: None)
        ctx.confirmed_commands = {"10.0.0.1": list(self.PUSHED)}
        return ctx

    @pytest.mark.parametrize("rejection", REJECTIONS)
    def test_the_push_raises_on_each_pattern(self, rejection):
        import re
        from modules.pipeline import IOS_ERROR_PATTERN
        assert re.search(IOS_ERROR_PATTERN, rejection), (
            f"{rejection!r} would be pushed and reported as success")

    @pytest.mark.parametrize("rejection", REJECTIONS)
    def test_capture_then_rollback_run_for_each_pattern(self, rejection):
        """A rejected push must still be read back and undone."""
        import modules.connection as C
        import modules.pipeline as P
        from modules.pipeline import _capture_failure_state, _stage_rollback

        ctx = self._ctx()
        # The push failed partway; something may already be on the device.
        ctx.push_results = {"10.0.0.1": {"ok": False, "error": rejection}}
        sent = []

        class _Fresh:
            def send_command(self, _cmd, read_timeout=None):
                # The device kept the interface line, rejected the description.
                return "hostname s4\ninterface GigabitEthernet0/1\n"

        orig = (_P._pre_change, C.with_temp_connection,
                C.get_persistent_connection, P._restore_config)
        _P._pre_change = lambda _ctx, ip: "hostname s4\n"
        C.with_temp_connection = lambda dev, func: func(_Fresh())
        C.get_persistent_connection = lambda dev, pool, lock: object()
        P._restore_config = lambda conn, cmds: sent.extend(cmds)
        try:
            _capture_failure_state(ctx)
            _stage_rollback(ctx)
        finally:
            (_P._pre_change, C.with_temp_connection,
             C.get_persistent_connection, P._restore_config) = orig

        state = ctx.failure_state["10.0.0.1"]
        assert state["push_ok"] is False
        assert state["device_changed"] is True, (
            "a partially applied push must be reported as a change")
        assert [[], "interface GigabitEthernet0/1"] in state["landed"]     # (chain, line), C501

        # The description was REJECTED — it is not in what landed — so there is
        # nothing to undo and it is reported instead. Undoing a line the device
        # refused would send a command answering something that never happened,
        # and with error_pattern live that command could itself be refused and
        # take the repair down.
        assert ctx.rollback_not_undone["10.0.0.1"] == [" description x"]
        # The interface DID land -- the capture shows it -- and the device did
        # not have it before, so this push created it and the rollback removes
        # it. The old expectation was `[]`, which left a created-but-empty
        # stanza on the device and reported "nothing to undo": the residue
        # defect in its partial-push form.
        assert sent == ["no interface GigabitEthernet0/1"], sent

    def test_c1963_a_push_that_succeeded_is_never_logged_as_failed(self, caplog):
        """C1963: a paired rollback reads back a push that SUCCEEDED (the run failed after
        it), so the failure-state log says so, never "despite a failed push"; a failed push
        keeps those words."""
        import logging

        import modules.connection as C
        from modules.pipeline import _capture_failure_state

        class _Fresh:
            def send_command(self, _cmd, read_timeout=None):
                return "hostname s4\ninterface GigabitEthernet0/1\n"

        orig = (_P._pre_change, C.with_temp_connection)
        _P._pre_change = lambda _ctx, ip: "hostname s4\n"
        C.with_temp_connection = lambda dev, func: func(_Fresh())
        said = {}
        try:
            for ok in (True, False):
                ctx = self._ctx()
                ctx.push_results = {ctx.selected_devices[0]["ip"]: {"ok": ok}}
                caplog.clear()
                with caplog.at_level(logging.WARNING, logger="modules.pipeline"):
                    _capture_failure_state(ctx)
                said[ok] = " ".join(r.getMessage() for r in caplog.records
                                    if "failure-state" in r.getMessage())
        finally:
            (_P._pre_change, C.with_temp_connection) = orig
        assert "s4 CHANGED by a push that succeeded" in said[True], said
        assert "despite a failed push" not in said[True], said
        assert "s4 CHANGED despite a failed push" in said[False], said

    @pytest.mark.parametrize("rejection", REJECTIONS)
    def test_a_line_that_DID_land_is_undone(self, rejection):
        """The other half: a partial push undoes the part that applied."""
        import modules.connection as C
        import modules.pipeline as P
        from modules.pipeline import _capture_failure_state, _stage_rollback

        ctx = self._ctx()
        ctx.push_results = {"10.0.0.1": {"ok": False, "error": rejection}}
        sent = []

        class _Fresh:
            def send_command(self, _cmd, read_timeout=None):
                # This time the description landed; something later was refused.
                return ("hostname s4\ninterface GigabitEthernet0/1\n"
                        " description x\n")

        orig = (_P._pre_change, C.with_temp_connection,
                C.get_persistent_connection, P._restore_config)
        _P._pre_change = lambda _ctx, ip: "hostname s4\n"
        C.with_temp_connection = lambda dev, func: func(_Fresh())
        C.get_persistent_connection = lambda dev, pool, lock: object()
        P._restore_config = lambda conn, cmds: sent.extend(cmds)
        try:
            _capture_failure_state(ctx)
            _stage_rollback(ctx)
        finally:
            (_P._pre_change, C.with_temp_connection,
             C.get_persistent_connection, P._restore_config) = orig

        assert ctx.rollback_performed is True
        assert ctx.rolled_back_ips == ["10.0.0.1"]
        # `interface GigabitEthernet0/1` is absent from the pre-change config
        # ("hostname s4\n"), so this push CREATED it and undoing a creation is
        # removing it. On a physical port `no interface` resets it to default,
        # which is the same claim: the state the device had before.
        assert sent == ["no interface GigabitEthernet0/1"], sent
        assert ctx.rollback_not_undone.get("10.0.0.1") is None

    def test_an_unreadable_capture_undoes_everything_pushed(self):
        """Conservative when you do not know what landed."""
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(self.PUSHED, "hostname s4\n", landed=None)
        assert undo == ["no interface GigabitEthernet0/1"]

    def test_a_rejected_push_is_a_rollback_target(self):
        """The filter that once excluded exactly this device."""
        from modules.nsot.deploy import rollback_commands
        undo = rollback_commands(self.PUSHED, "hostname s4\n")
        assert undo == ["no interface GigabitEthernet0/1"]


class TestTheNotesListingEvaluatesApplicability:
    """The listing reported every stored record, not the ones that block.

    ``rolled_back_note()`` without a program returns the raw note — correct for
    reading one, wrong for answering "what is blocked". After 3B the listing
    said s4 was rolled back while the plan said s4 was deployable, because the
    intent had since been reverted and the failing program was no longer what
    would be sent. Two answers to one question, and the operator reads the
    wrong one first.
    """

    FAILED = ["interface Loopback0", " description 3B test", "exit"]

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import hostvars, repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        hostvars.write_committed_text(repo, "s4", "hostname: s4\n")
        R.save_host_vars("Lab", ["s4"], message="host_vars: s4 initial", source="test")
        hostvars.record_rolled_back(
            repo, "s4", hostvars.intent_commits(repo, "s4")[0]["sha"],
            reason="verify failed", commands=self.FAILED)
        return repo, hostvars

    def _listing(self, monkeypatch, program):
        """`rolled_back_notes`, the one classifier Needs attention reads (the JSON route that
        also served it, /templatize/rolled-back, left at 7.8 on 2026-10-15)."""
        import routes.deploy as D
        import routes.templatize as T

        monkeypatch.setattr(D, "_artifact_for", lambda *a: (("art", "cap"), ""))
        monkeypatch.setattr(D, "_current_program", lambda art, cap: program)
        return T.rolled_back_notes("Lab")

    def test_a_note_whose_program_still_applies_is_listed_as_blocking(
            self, lab, monkeypatch):
        body = self._listing(monkeypatch, self.FAILED)
        assert "s4" in body["applies"]
        assert body["applies"]["s4"]["applicability"] == "blocking"
        assert len(body["applies"]) == 1

    def test_a_note_that_no_longer_applies_is_not_listed_as_blocking(
            self, lab, monkeypatch):
        """The 3B case: intent reverted, nothing would be sent."""
        body = self._listing(monkeypatch, [])
        assert body["applies"] == {}
        assert body["stale"]["s4"]["applicability"] == "no longer applies"

    def test_the_record_is_kept_not_deleted(self, lab, monkeypatch):
        """It is real history, and the retry log refers to it."""
        body = self._listing(monkeypatch, [])
        assert body["stale"]["s4"]["commands"] == self.FAILED
        assert body["stale"]["s4"]["reason"] == "verify failed"

    def test_an_uncomputable_program_is_reported_as_standing(
            self, lab, monkeypatch):
        """Unknown must not read as cleared — the same rule as the capture."""
        import routes.deploy as D
        import routes.templatize as T

        def _boom(*a):
            raise RuntimeError("cannot render")

        monkeypatch.setattr(D, "_artifact_for", lambda *a: (("art", "cap"), ""))
        monkeypatch.setattr(D, "_current_program", _boom)
        body = T.rolled_back_notes("Lab")

        assert body["applies"]["s4"]["applicability"] == "unknown"
        assert len(body["applies"]) == 1


@pytest.mark.usefixtures("intent_matches")
class TestABatchCommitsOnceAndLeavesABaseline:
    """A batch is an event, and the record should say so.

    Three per-device commits are not wrong — each is truthful — but they leave
    no single reference for "the network after this batch". ``baseline/<ts>``
    only appeared when one ``save_golden`` call changed more than one device,
    so a three-device batch made three one-device calls and produced no
    baseline at all. Run 2's golden has none either.
    """

    @pytest.fixture
    def lab(self, tmp_path, monkeypatch):
        from modules.nsot import repo as R
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 50,
                            }.get(key, default))
        list_dir = tmp_path / "lab"
        list_dir.mkdir()
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
        repo = str(list_dir / "config_repo")
        R.init_repo(repo)
        for name, ip in (("r2", "203.0.113.12"), ("s3", "203.0.113.23"),
                         ("s4", "203.0.113.24")):
            M.upsert_device(repo, f"uid:{name}", name, ip, platform="cisco_ios")
        return repo

    def _result(self, device, outcome="deployed", config=None):
        from modules.nsot.deploy import DEPLOYED, FAILED
        entry = {"device": device,
                 "outcome": DEPLOYED if outcome == "deployed" else FAILED}
        if outcome == "deployed":
            entry["golden_pending"] = [{
                "hostname": device,
                "config_text": config or f"hostname {device}\n description batch 4\n",
                "mgmt_ip": {"r2": "203.0.113.12", "s3": "203.0.113.23",
                            "s4": "203.0.113.24"}[device],
                "netbox_id": None, "device_uid": device}]
        return entry

    def _commit(self, lab, results):
        from routes.deploy import _commit_batch_golden
        return _commit_batch_golden("Lab", {"results": results})

    def _tags(self, repo):
        from modules.nsot import repo as R
        _rc, out, _ = R.git(repo, "tag", "--list")
        return sorted(out.split())

    def test_three_of_three_makes_one_commit_three_tags_and_a_baseline(self, lab, monkeypatch):
        import modules.device as D
        from modules.nsot import repo as R
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": h, "ip": f"203.0.113.{i}"}
                                               for i, h in enumerate(["r2", "s3", "s4"], 12)])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))

        outcome = self._commit(lab, [self._result(d) for d in ("r2", "s3", "s4")])
        assert outcome["ok"] is True

        _rc, subjects, _ = R.git(lab, "log", "--format=%s")
        golden = [s for s in subjects.splitlines() if s.startswith("golden:")]
        assert len(golden) == 1, f"expected one commit, got {golden}"
        assert "3 device(s)" in golden[0]

        tags = self._tags(lab)
        assert len([t for t in tags if t.startswith("golden/")]) == 3
        assert len([t for t in tags if t.startswith("baseline/")]) == 1

    def test_the_saves_judgement_against_intent_is_kept_for_the_result(self, lab):
        """C3586: the save judges each capture against committed intent (`save_golden`'s
        ``intent``); the batch's answer kept only the restored intent under that key, so no
        result could name a device saved away from its intent. It is kept as
        ``intent_match``, one judgement per device recorded."""
        outcome = self._commit(lab, [self._result("r2"), self._result("s3"),
                                     self._result("s4", outcome="failed")])
        assert outcome["ok"] is True
        assert set(outcome["intent_match"]) == {"r2", "s3"}, outcome["intent_match"]
        assert all(m.get("state") in ("match", "differs", "unknown")
                   for m in outcome["intent_match"].values()), outcome["intent_match"]

    def test_two_of_three_names_the_subset_in_subject_and_trailers(self, lab):
        from modules.nsot import repo as R

        self._commit(lab, [self._result("r2"), self._result("s3"),
                           self._result("s4", outcome="failed")])

        _rc, body, _ = R.git(lab, "log", "-1", "--format=%s%n%b")
        assert "2 device(s)" in body
        assert "Devices: r2,s3" in body
        assert "Failed-Devices: s4" in body

        tags = self._tags(lab)
        assert sorted(t.split("/")[1] for t in tags if t.startswith("golden/")) \
            == ["r2", "s3"]
        # A failed device means this is not the network's state.
        assert [t for t in tags if t.startswith("baseline/")] == []

    def test_zero_of_three_commits_nothing(self, lab):
        from modules.nsot import repo as R

        _rc, before, _ = R.git(lab, "rev-list", "--count", "HEAD")
        outcome = self._commit(lab, [self._result(d, outcome="failed")
                                     for d in ("r2", "s3", "s4")])
        _rc, after, _ = R.git(lab, "rev-list", "--count", "HEAD")

        assert outcome["commit"] == ""
        assert before == after
        assert self._tags(lab) == []

    def test_a_single_device_batch_earns_a_baseline_only_if_it_is_the_fleet(self, lab, monkeypatch):
        """A baseline marks a moment, not a device count — but it asserts the
        *network's* state, so it needs the whole inventory."""
        import modules.device as D
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": "s4",
                                                "ip": "203.0.113.24"}])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))
        self._commit(lab, [self._result("s4")])
        tags = self._tags(lab)
        assert [t for t in tags if t.startswith("golden/")] != []
        assert len([t for t in tags if t.startswith("baseline/")]) == 1

    def test_a_partial_fleet_does_not_earn_a_baseline(self, lab, monkeypatch):
        """Three of nine devices says nothing about the other six."""
        import modules.device as D
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": h, "ip": f"203.0.113.{i}"}
                                               for i, h in enumerate(
                                                   ["r1", "r2", "s3", "s4"], 11)])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))
        self._commit(lab, [self._result(d) for d in ("r2", "s3", "s4")])
        assert [t for t in self._tags(lab) if t.startswith("baseline/")] == []

    def test_the_baseline_points_at_the_batch_commit(self, lab, monkeypatch):
        import modules.device as D
        from modules.nsot import repo as R
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": "r2", "ip": "203.0.113.12"},
                                               {"hostname": "s3", "ip": "203.0.113.23"}])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))

        self._commit(lab, [self._result(d) for d in ("r2", "s3")])
        baseline = next(t for t in self._tags(lab) if t.startswith("baseline/"))
        _rc, tagged, _ = R.git(lab, "rev-list", "-n", "1", baseline)
        _rc, head, _ = R.git(lab, "rev-parse", "HEAD")
        assert tagged.strip() == head.strip()


class TestACrashedBatchCanRecoverItsCaptures:
    """Between stage 8.5 and the batch commit, a capture is on the device and
    in this process and nowhere else.

    The device cannot be re-read later to reconstruct it — by then it may have
    changed again — so a crash in that window loses the record of what was
    actually deployed.
    """

    @pytest.fixture
    def repo(self, tmp_path):
        from modules.nsot import repo as R
        path = str(tmp_path / "config_repo")
        R.init_repo(path)
        return path

    def test_a_capture_is_staged_as_the_device_completes(self, repo):
        from modules.nsot import repo as R
        R.stage_post_deploy(repo, "s4", "hostname s4\n description batch 4\n")
        assert R.staged_post_deploy(repo) == {
            "s4": "hostname s4\n description batch 4\n"}

    def test_staged_captures_survive_for_every_device(self, repo):
        from modules.nsot import repo as R
        for name in ("r2", "s3", "s4"):
            R.stage_post_deploy(repo, name, f"hostname {name}\n")
        assert sorted(R.staged_post_deploy(repo)) == ["r2", "s3", "s4"]

    def test_committing_clears_them(self, repo):
        from modules.nsot import repo as R
        R.stage_post_deploy(repo, "s4", "hostname s4\n")
        R.clear_post_deploy_staging(repo, ["s4"])
        assert R.staged_post_deploy(repo) == {}

    def test_a_failed_commit_leaves_them_for_recovery(self, repo):
        from modules.nsot import repo as R
        R.stage_post_deploy(repo, "s4", "hostname s4\n")
        R.clear_post_deploy_staging(repo, ["r2"])    # a different device
        assert "s4" in R.staged_post_deploy(repo)

    def test_the_staging_area_is_gitignored(self, repo):
        with open(os.path.join(repo, ".gitignore"), encoding="utf-8") as fh:
            assert ".nsot/staging/" in fh.read()


class TestEachPathsBaselineIsKeyedOnItsOwnClaim:
    """A deploy baseline and a restore baseline assert different things.

    * deploy: *this commit's goldens are the network*. The goldens ARE the
      post-deploy captures, so for devices that succeeded it is true by
      construction — what remains is coverage.
    * restore: *the network is back to the ref's state*. A claim about
      content, so it is measured.

    An earlier version measured content on both and compared a rendered
    template against a device. A render is a statement of intent, not a whole
    config, so every unmodelled construct read as a difference and a whole-fleet
    template deploy would have been denied a baseline it had earned.
    """

    FLEET = ["r2", "s3", "s4"]

    @pytest.fixture
    def fleet(self, monkeypatch, tmp_path):
        import modules.device as D
        # The batch's own list's inventory is read (C215): resolve it here.
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path))
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": h, "ip": f"203.0.113.{i}"}
                                               for i, h in enumerate(self.FLEET, 12)])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))

    def _pending(self, device, config, target=None):
        entry = {"hostname": device, "config_text": config,
                 "mgmt_ip": "203.0.113.1", "netbox_id": None,
                 "device_uid": device}
        if target is not None:
            entry["target_config"] = target
        return entry

    def test_a_whole_fleet_template_deploy_earns_a_baseline(self, fleet):
        """The render differs from the device by every unmodelled construct;
        that is not a reason to deny the tag."""
        from routes.deploy import _baseline_earned

        pending = [self._pending(d, f"hostname {d}\nboot-start-marker\n",
                                 target=f"hostname {d}\n")
                   for d in self.FLEET]
        outcome = _baseline_earned({}, pending, [], source_ref="", list_name="Lab")
        assert outcome["baseline"] is True, outcome["baseline_reasons"]

    def test_a_failed_device_denies_it(self, fleet):
        from routes.deploy import _baseline_earned
        pending = [self._pending(d, f"hostname {d}\n") for d in ("r2", "s3")]
        outcome = _baseline_earned({}, pending, ["s4"], source_ref="", list_name="Lab")
        assert outcome["baseline"] is False
        assert "did not succeed" in outcome["baseline_reasons"][0]

    def test_a_partial_fleet_denies_it(self, fleet):
        from routes.deploy import _baseline_earned
        pending = [self._pending("s3", "hostname s3\n")]
        outcome = _baseline_earned({}, pending, [], source_ref="", list_name="Lab")
        assert outcome["baseline"] is False
        assert "not targeted" in outcome["baseline_reasons"][0]

    def test_a_restore_that_matches_the_ref_earns_a_baseline(self, fleet):
        from routes.deploy import _baseline_earned
        pending = [self._pending(d, f"hostname {d}\n", target=f"hostname {d}\n")
                   for d in self.FLEET]
        outcome = _baseline_earned({}, pending, [],
                                   source_ref="baseline/20260920T212325Z-migrated",
                                   list_name="Lab")
        assert outcome["baseline"] is True, outcome["baseline_reasons"]

    def test_a_restore_leaving_residue_is_denied_and_names_the_device(self, fleet):
        """The case the tag must not overclaim: one device still differs."""
        from routes.deploy import _baseline_earned

        pending = [self._pending("r2", "hostname r2\n", target="hostname r2\n"),
                   self._pending("s3", "hostname s3\n", target="hostname s3\n"),
                   self._pending("s4",
                                 "hostname s4\ninterface Loopback0\n description left over\n",
                                 target="hostname s4\n")]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")

        assert outcome["baseline"] is False
        assert "s4" in outcome["baseline_reasons"][-1]
        assert [r["device"] for r in outcome["residual"]] == ["s4"]
        assert outcome["residual"][0]["still_differs"]

    def test_volatile_lines_and_bare_bangs_do_not_decide_it(self, fleet):
        """A flat comparison turned on `!` and on ordering."""
        from routes.deploy import _baseline_earned

        target = "hostname s3\n!\ninterface Loopback0\n description x\n!\n"
        capture = ("! Golden config — s3 (203.0.113.23)\n"
                   "interface Loopback0\n description x\n!\nhostname s3\n")
        pending = [self._pending(d, capture.replace("s3", d),
                                 target=target.replace("s3", d))
                   for d in self.FLEET]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")
        assert outcome["baseline"] is True, outcome["baseline_reasons"]


class TestARestoreBaselineIsEarnedByMeasurementNotByPath:
    """The tag rule's tightening: *a skipped device counts only if MEASURED.*

    Which replaces "every targeted device succeeded" for restore with **every
    inventory device measured equivalent to the ref, whatever path got it
    there**. Pushed, already matching, or one line short — the tag does not
    care how a device arrived, only that this batch read it back and compared.

    The load-bearing half is the negative: a device the batch never read
    contributes no evidence, so it denies the tag rather than being assumed
    fine. "It had nothing to send" is a conclusion drawn from a STORED
    capture, which is a record of an earlier moment.
    """

    FLEET = ["r2", "s3", "s4"]

    @pytest.fixture
    def fleet(self, monkeypatch, tmp_path):
        import modules.device as D
        # The batch's own list's inventory is read (C215): resolve it here.
        monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path))
        monkeypatch.setattr(D, "load_saved_devices",
                            lambda path=None: [{"hostname": h, "ip": f"203.0.113.{i}"}
                                               for i, h in enumerate(self.FLEET, 12)])
        monkeypatch.setattr(D, "get_current_device_list",
                            lambda: ("Lab", "devices.csv"))

    def _pending(self, device, config, target=None, sent_nothing=False):
        entry = {"hostname": device, "config_text": config,
                 "mgmt_ip": "203.0.113.1", "netbox_id": None,
                 "device_uid": device, "sent_nothing": sent_nothing}
        if target is not None:
            entry["target_config"] = target
        return entry

    def test_a_device_that_needed_nothing_still_counts_when_measured(self, fleet):
        from routes.deploy import _baseline_earned

        pending = [self._pending("r2", "hostname r2\n", target="hostname r2\n"),
                   self._pending("s3", "hostname s3\n", target="hostname s3\n"),
                   # Sent nothing, but read back and compared.
                   self._pending("s4", "hostname s4\n", target="hostname s4\n",
                                 sent_nothing=True)]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")

        assert outcome["baseline"] is True, outcome["baseline_reasons"]
        assert outcome["measured"] == ["r2", "s3", "s4"]

    def test_a_device_that_was_never_read_denies_the_tag(self, fleet):
        """The old behaviour: absent from `pending` read as "fine"."""
        from routes.deploy import _baseline_earned

        pending = [self._pending(d, f"hostname {d}\n", target=f"hostname {d}\n")
                   for d in ("r2", "s3")]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")

        assert outcome["baseline"] is False
        assert any("s4" in reason for reason in outcome["baseline_reasons"])
        assert "s4" not in outcome["measured"]

    def test_a_device_read_back_but_with_no_reference_is_not_a_pass(self, fleet):
        """Missing evidence is not evidence of a match."""
        from routes.deploy import _baseline_earned

        pending = [self._pending("r2", "hostname r2\n", target="hostname r2\n"),
                   self._pending("s3", "hostname s3\n", target="hostname s3\n"),
                   self._pending("s4", "hostname s4\n", target=None)]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")

        assert outcome["baseline"] is False
        assert [r["device"] for r in outcome["residual"]] == ["s4"]

    def test_residue_denies_a_restore_baseline_by_design(self, fleet):
        """Merge-only cannot remove residue, so the network is NOT at the ref.

        This is the false promise the rebuild exists to stop making, and it is
        caught by measurement rather than by a rule about the mode.
        """
        from routes.deploy import _baseline_earned

        pending = [self._pending("r2", "hostname r2\n", target="hostname r2\n"),
                   self._pending("s3", "hostname s3\n", target="hostname s3\n"),
                   self._pending("s4", "hostname s4\nlogging host 198.51.100.9\n",
                                 target="hostname s4\n")]
        outcome = _baseline_earned({}, pending, [], source_ref="baseline/x", list_name="Lab")

        assert outcome["baseline"] is False
        assert [r["device"] for r in outcome["residual"]] == ["s4"]

    def test_a_deploy_baseline_does_not_require_measurement(self, fleet):
        """Coverage, not content — the two claims stay different."""
        from routes.deploy import _baseline_earned

        pending = [self._pending(d, f"hostname {d}\nboot-start-marker\n",
                                 target=f"hostname {d}\n")
                   for d in self.FLEET]
        outcome = _baseline_earned({}, pending, [], source_ref="", list_name="Lab")
        assert outcome["baseline"] is True, outcome["baseline_reasons"]


class TestADeviceWithNothingToSendIsStillRead:
    """`_measure_unchanged`: the read that turns an inference into a fact."""

    def _device(self):
        return {"ip": "203.0.113.14", "hostname": "s4", "device_type": "cisco_ios"}

    def test_it_returns_a_capture_shaped_like_stage_8_5s(self, tmp_path, monkeypatch):
        import routes.deploy as RD
        from modules.nsot import repo as R

        repo = tmp_path / "config_repo"
        R.init_repo(str(repo))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path))
        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, fn: "hostname s4\nlive\n")
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: default)

        out = RD._measure_unchanged("Lab", self._device(), "s4", "hostname s4\n")

        assert len(out) == 1
        assert out[0]["config_text"] == "hostname s4\nlive\n"
        assert out[0]["target_config"] == "hostname s4\n"
        assert out[0]["sent_nothing"] is True
        assert set(out[0]) >= {"hostname", "config_text", "mgmt_ip",
                               "netbox_id", "device_uid"}

    def test_the_capture_is_staged_across_the_crash_window(self, tmp_path, monkeypatch):
        import routes.deploy as RD
        from modules.nsot import repo as R

        repo = tmp_path / "config_repo"
        R.init_repo(str(repo))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path))
        monkeypatch.setattr("modules.connection.with_temp_connection",
                            lambda dev, fn: "hostname s4\nlive\n")
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: default)

        RD._measure_unchanged("Lab", self._device(), "s4", "hostname s4\n")
        assert R.staged_post_deploy(str(repo))["s4"] == "hostname s4\nlive\n"

    def test_a_failed_read_yields_no_measurement_rather_than_a_guess(
            self, tmp_path, monkeypatch):
        """An unreachable device must not be recorded as matching."""
        import routes.deploy as RD
        from modules.nsot import repo as R

        R.init_repo(str(tmp_path / "config_repo"))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path))

        def _boom(dev, fn):
            raise OSError("unreachable")
        monkeypatch.setattr("modules.connection.with_temp_connection", _boom)
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: default)

        assert RD._measure_unchanged("Lab", self._device(), "s4", "x") == []


class TestTheCommitLandsInTheListTheDeployStartedIn:
    """Switching lists mid-deploy must not redirect the golden commit.

    The pipeline asked `get_current_list_name()` for its target repo at three
    points, all AFTER the push — including `save_golden`. That function reads
    `current_list` out of a file on disk on every call: not per-request, not
    per-thread, and rewritten by any request that switches lists.

    A deploy spans the push plus a convergence settle window of 45s (OSPF),
    60s (BGP) or 90s (RIP). Switching lists in the UI while waiting is one
    click and a natural thing to do. Stage 8.5 then committed network A's
    captured configs into network B's repository.

    `allow_new=False` hid this in the easy case — a device B had never heard of
    failed identity resolution and errored. That protection disappears exactly
    when it matters: two networks that both contain `r1` resolve cleanly, and
    A's running config is committed as B's golden. Silently.
    """

    IP = "203.0.113.31"

    def _ctx(self, list_name, settle_hook):
        import threading
        from modules.pipeline import PipelineContext

        ctx = PipelineContext(
            config_type="template",
            device_ips=[self.IP],
            params={"skip_route_check": True}, ip_params_map={},
            selected_devices=[{"ip": self.IP, "hostname": "r1",
                               "device_uid": "r1-uid"}],
            connections_pool={},
            pool_lock=threading.Lock(), config_id="tpl-r1",
            list_name=list_name,
            settle_sleep=settle_hook,
        )
        ctx.confirmed_commands = {self.IP: ["interface Loopback0",
                                            " description switched-mid-run",
                                            "exit"]}
        return ctx

    def test_a_list_switch_during_convergence_does_not_move_the_commit(
            self, tmp_path, monkeypatch):
        from modules import pipeline as P

        saved = {}
        active = {"list": "campus"}

        # The global the pipeline used to consult.
        monkeypatch.setattr("modules.config.get_current_list_name",
                            lambda: active["list"])
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path / name))

        def _capture_save(list_name, items, **kwargs):
            saved["list_name"] = list_name
            return {"ok": True, "commit": "deadbeef", "changed": ["r1"],
                    "unchanged": [], "tags": []}
        monkeypatch.setattr("modules.nsot.repo.save_golden", _capture_save)
        monkeypatch.setattr("modules.nsot.repo.stage_post_deploy",
                            lambda *a, **k: None)

        monkeypatch.setattr(P, "_push_config", lambda d, c, p, l: "ok")
        for stage in ("_stage_netbox_query", "_stage_ci_gate",
                      "_stage_pre_snapshot", "_stage_config_diff"):
            monkeypatch.setattr(P, stage, lambda ctx: None)

        def _post_snapshot(ctx):
            ctx.post_snapshots = {self.IP: {"running_config": "hostname r1\n"}}
        monkeypatch.setattr(P, "_stage_post_snapshot", _post_snapshot)

        # THE EVENT: verify is where the 45-90s settle windows are spent, and
        # where the operator has time to click another list.
        # Verify passes on r1: a device whose verify did not pass has its save held and
        # records no golden (C3568), so the commit this test follows needs a verified device.
        def _verify_while_the_operator_switches(ctx):
            active["list"] = "branch"
            ctx.verify_result[self.IP] = {"ok": True}
        monkeypatch.setattr(P, "_stage_verify", _verify_while_the_operator_switches)

        P.PipelineRunner(self._ctx("campus", lambda _s: None)).run()

        assert active["list"] == "branch", "the fixture must actually switch"
        assert saved.get("list_name") == "campus", (
            "the golden commit followed the ACTIVE list instead of the list the "
            f"deploy started in: {saved.get('list_name')!r}")

    def test_the_context_carries_the_list_the_route_resolved(self):
        """routes/deploy.py must hand its list_name to the pipeline."""
        import inspect
        import routes.deploy as RD

        source = inspect.getsource(RD._deploy_one)
        assert "list_name=list_name" in source, (
            "_deploy_one builds the PipelineContext and has list_name in scope; "
            "not passing it puts the pipeline back on the global")

    def test_the_pipeline_does_not_consult_the_active_list(self):
        """One permitted fallback, in one named function, and it logs."""
        import inspect
        from modules import pipeline as P

        source = inspect.getsource(P)
        uses = [l.strip() for l in source.splitlines()
                if "get_current_list_name" in l and not l.strip().startswith("#:")]
        # Only _list_of's import and call may remain.
        assert len(uses) == 2, uses
        assert "get_current_list_name" in inspect.getsource(P._list_of)

    def test_the_fallback_warns_when_a_caller_supplies_nothing(self, caplog):
        import logging
        from modules import pipeline as P

        class _Bare:
            list_name = ""
        with caplog.at_level(logging.WARNING):
            P._list_of(_Bare())
        assert any("no list_name on the context" in r.message for r in caplog.records)
