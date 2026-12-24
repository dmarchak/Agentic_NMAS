"""Every confirm- or approve-gated route declares its preview, hash, verify, rollback and record
(modules/operation_stages.py; the operator, 2026-10-02, rules_audit check 3). The population
is the gate table's own; every reference resolves (an endpoint, a field the view or its helper
reads, an importable function); a stage that does not apply says why, and a gap is MISSING
with its reason, the gaps pinned so they only shrink. Controls: an undeclared gated route, a
reference to nothing, and a stage with no reason are each found.
"""

import importlib
import inspect

import pytest

from modules import operation_stages as S
from modules import route_gates as G

KINDS = ("confirm", "approve")


def population():
    return {ep for ep, gate in G.GATES.items() if gate.kind in KINDS}


@pytest.fixture(scope="module")
def app():
    import app as A
    return A.app


def _resolve(dotted):
    mod, _, attr = dotted.rpartition(".")
    return getattr(importlib.import_module(mod), attr)


def problems(stages, app, gated):
    out = []
    missing = gated - set(stages)
    ghosts = set(stages) - gated
    out += [f"{ep}: gated {G.GATES[ep].kind} with no stages declared" for ep in sorted(missing)]
    out += [f"{ep}: declared but not gated confirm or approve" for ep in sorted(ghosts)]
    endpoints = {r.endpoint for r in app.url_map.iter_rules()}
    for ep, st in stages.items():
        if ep not in gated:
            continue
        for name, value in st._asdict().items():
            if value.startswith(("n/a:", "MISSING:")):
                if len(value.split(":", 1)[1].split()) < 3:
                    out.append(f"{ep}.{name}: says {value!r} with no reason")
                continue
            if name == "preview":
                if value not in endpoints:
                    out.append(f"{ep}.preview: {value} is no endpoint")
            elif name == "hash":
                field, _, where = value.partition(" in ")
                fn = _resolve(where) if where else app.view_functions.get(ep)
                src = inspect.getsource(fn) if fn else ""
                if f'"{field}"' not in src and f"'{field}'" not in src:
                    out.append(f"{ep}.hash: {field!r} is not read by {where or 'the view'}")
            else:
                # A stage done by more than one function names each, joined by ", " (C1002).
                for one in value.split(", "):
                    try:
                        _resolve(one)
                    except (ImportError, AttributeError, ValueError) as exc:
                        out.append(f"{ep}.{name}: {one} does not resolve ({exc})")
    return out


def missing_count(stages):
    return sum(1 for st in stages.values() for v in st if v.startswith("MISSING:"))


def test_every_gated_route_declares_its_stages_and_every_reference_resolves(app):
    gated = population()
    assert len(gated) >= 38, len(gated)                       # the floor
    assert problems(S.STAGES, app, gated) == []


def test_the_gaps_only_shrink():
    assert missing_count(S.STAGES) <= S.MISSING_CEILING, missing_count(S.STAGES)


def test_the_operations_that_change_a_device_have_every_stage(app):
    """The deploy pipeline's entry points and rotate carry all five, no gap. A restore is the
    v2 device page's (today's golden.restore_apply left at 7.8, 2026-10-17), and so is a
    rotation (today's rotate.apply left at 7.8, 2026-10-17, P7-24; today's deploy.apply the
    same day, P7-25)."""
    for ep in ("device_v2.deploy_confirm", "device_v2.restore_confirm",
               "v2.profile_apply_confirm", "device_v2.rotate_confirm"):
        assert not any(v.startswith(("MISSING", "n/a")) for v in S.STAGES[ep]), ep


def job_problems(jobs):
    """Every stage of a routeless operation (`S.JOBS`) a reference that resolves: ``hash`` a
    field the named function reads, the rest an importable function; none ``n/a`` or
    ``MISSING``, since a job that changes a device has every stage."""
    out = []
    for name, st in jobs.items():
        for stage, value in st._asdict().items():
            if value.startswith(("n/a", "MISSING")):
                out.append(f"{name}.{stage}: {value!r}, and a job that changes a device has it")
                continue
            if stage == "hash":
                field, _, where = value.partition(" in ")
                try:
                    src = inspect.getsource(_resolve(where)) if where else ""
                except (ImportError, AttributeError, ValueError) as exc:
                    out.append(f"{name}.hash: {where} does not resolve ({exc})")
                    continue
                if f'"{field}"' not in src and f"'{field}'" not in src:
                    out.append(f"{name}.hash: {field!r} is not read by {where or 'nothing'}")
                continue
            try:
                _resolve(value)
            except (ImportError, AttributeError, ValueError) as exc:
                out.append(f"{name}.{stage}: {value} does not resolve ({exc})")
    return out


def test_the_heal_a_job_with_no_route_declares_its_five_stages():
    """Board H, section 11: the automatic heal has no route, so it is held here, by name; and
    the Self-healing switch's batch (C3829), which changes devices from a configure-gated
    route, outside the confirm and approve population."""
    assert set(S.JOBS) >= {"heal_to_intent", "heal_batch"}
    assert job_problems(S.JOBS) == []


def test_a_job_reference_to_nothing_and_a_gap_are_found():
    jobs = {"heal_to_intent": S.JOBS["heal_to_intent"]._replace(
        hash="no_such_field in modules.heal.act.apply_decision",
        record="modules.heal.decisions.no_such_function", rollback="n/a: not built yet here")}
    got = job_problems(jobs)
    assert any(p.startswith("heal_to_intent.hash: 'no_such_field'") for p in got), got
    assert any(p.startswith("heal_to_intent.record:") for p in got), got
    assert any(p.startswith("heal_to_intent.rollback:") for p in got), got


class TestTheControls:
    def test_an_undeclared_gated_route_is_found(self, app):
        stages = dict(S.STAGES)
        stages.pop("device_v2.deploy_confirm")   # deploy.apply until 7.8 (P7-25)
        assert "device_v2.deploy_confirm: gated confirm with no stages declared" in problems(
            stages, app, population())

    def test_a_reference_to_nothing_is_found(self, app):
        stages = dict(S.STAGES)
        stages["device_v2.persist_confirm"] = S.STAGES["device_v2.persist_confirm"]._replace(
            preview="device_v2.no_such_preview", hash="no_such_field",
            record="modules.nsot.persist_op.no_such_function")
        got = problems(stages, app, population())
        assert any("device_v2.persist_confirm.preview" in p for p in got)
        assert any("device_v2.persist_confirm.hash" in p for p in got)
        assert any("device_v2.persist_confirm.record" in p for p in got)

    def test_c1002_each_of_two_named_records_is_resolved(self, app):
        """C1002: a route whose stage two functions do names both; each must resolve, so one
        to nothing beside a real one is found."""
        assert S.STAGES["netbox_v2.confirm"].record == (
            "modules.netbox_guard.record_modified, modules.netbox_guard.record_removal")
        stages = dict(S.STAGES)
        stages["netbox_v2.confirm"] = S.STAGES["netbox_v2.confirm"]._replace(
            record="modules.netbox_guard.record_modified, modules.netbox_guard.no_such_record")
        got = [p for p in problems(stages, app, population())
               if p.startswith("netbox_v2.confirm.record")]
        assert len(got) == 1, got
        assert got[0].startswith("netbox_v2.confirm.record: modules.netbox_guard.no_such_record "
                                 "does not resolve"), got

    def test_a_stage_with_no_reason_is_found(self, app):
        stages = dict(S.STAGES)
        # Its example was today's /run_command until it left at 7.8 (P7-22, 2026-10-17), then
        # today's persist.apply until it left the same day (P7-24).
        stages["device_v2.persist_confirm"] = S.STAGES["device_v2.persist_confirm"]._replace(
            verify="n/a:")
        assert "device_v2.persist_confirm.verify: says 'n/a:' with no reason" in problems(
            stages, app, population())
