"""T5 (the SDN platform design revision 6, section 15; section 4's "how every is held"): every
function that sends to a device, a controller or an app endpoint reaches the protected set's
guard (`modules/protected.py`) before it sends, or is declared, with why, as one whose send can
change no protected kind, or is a named gap with its register row.

**The populations, each defined by a property, never a list of names:**
- **device sends:** C101's command-string scan (`tests/test_session_write_guard._writer_sites`):
  every command the program sends that the read-only allowlist refuses, config-mode sends and
  saves included, grouped by the module-level function holding the send;
- **controller sends:** every call, outside the driver itself, of a `ControllerDriver` method
  whose own body writes (`_driver_writes`, read from modules/sdn/drivers/base.py by parsing: the
  public methods calling ``self._write``, ``self._apply`` or ``self._call("apply", ...)``), on a
  receiver that is not an imported module;
- **HTTP writes in the SDN, app and job code** (an app endpoint's policy push would be one): every
  ``.request``/``.post``/``.put``/``.patch``/``.delete`` call under modules/sdn, modules/apps and
  modules/jobs, which may live only in the driver's one channel (`ControllerDriver._http`).

**Reaching the guard** is read off the code: the send's function, or every function of its
module that calls it, calls the declared planner, and the planner calls the declared guard
function, which calls ``protected.<...>``. A planted sender the scan does not know fails it, and
so does a planner that stops asking.
"""

import ast
import os
import re
import sys

import pytest

from tests import source_index
from tests.source_index import tracked
from tests.test_session_write_guard import _writer_sites

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRIVER = "modules/sdn/drivers/base.py"

#: Each send that reaches B: (sender's file, its module-level function) -> (the planner the
#: sender's operation runs first, in the same file; the function that asks B, file and name).
GUARDED = {
    # The flow-operation core: SDN › Flows, the closed loop's responses and their re-apply all
    # send through `_send` (and `_rollback`'s undo of what landed), after `plan`, which asks
    # `protected.flow_refusal` itself (C2379).
    ("modules/sdn/flow_ops.py", "_send"): ("plan", ("modules/sdn/flow_ops.py", "plan")),
    ("modules/sdn/flow_ops.py", "_rollback"): ("plan", ("modules/sdn/flow_ops.py", "plan")),
    # An Open vSwitch server's OpenFlow configuration: `apply` plans again, and the plan renders
    # through `openflow_templates.render`, which asks `protected.ports_refusal` (C2588, C2589).
    ("modules/sdn/ovs_config.py", "apply"): ("plan",
                                             ("modules/sdn/openflow_templates.py", "render")),
    # A vendor switch's OpenFlow configuration (Lab 9 Objective 2, C2902): `_cli_apply` plans
    # again through `_cli_plan`, which renders through `openflow_templates.render` (B's
    # `protected.ports_refusal`) before the differences are computed.
    ("modules/sdn/openflow_config.py", "_cli_apply"): (
        "_cli_plan", ("modules/sdn/openflow_templates.py", "render")),
    # Restore intent (C4469): a replace changes every line it differs on, so its run (`apply`,
    # the one function of its module sending through the held line) judges again under its
    # hold first, and `judge` asks B (`_protected_gate`: every protected interface and VLAN
    # the same in the file as in running). The scan reads module-level callers only: the
    # replace probe (outside the product, onto the device's own running copy) and a Mercury
    # file's delete (`ReplaceSession.delete_file`) send through it too, neither changing a
    # protected kind.
    ("modules/nsot/restore_intent.py", "send_wait"): (
        "judge", ("modules/nsot/restore_intent.py", "_protected_gate")),
    # The Cisco deploy pipeline (C2782): every deploy, restore, batch apply and heal sends
    # through `_push_via_netmiko` (directly, or by `_push_config`'s SSH path) from stage 6,
    # `deploy`, which the run starts only after stage 5, `config_diff`, passed; stage 5 asks B
    # of every device's program against this run's pre-change read (`_protected_refusals`,
    # `protected.program_refusal`). The reach is the run's stage order (`_after_stage`).
    ("modules/pipeline.py", "_push_via_netmiko"): (
        "_stage_config_diff", ("modules/pipeline.py", "_protected_refusals")),
    # An app deploy (C2784): `send` asks B itself before it stages anything, holding the
    # controller (`owned_classes_refusal`: each protected class an app's manifest says it owns
    # against the network's owners, `protected.app_classes_refusal`); the deploy's plan
    # (`deploy_op.build`) asks the same function, so the preview refuses as the send does.
    ("modules/apps/transport.py", "send"): (
        "owned_classes_refusal", ("modules/apps/transport.py", "owned_classes_refusal")),
    # The port bounce's session (C2783): its one write, `held_send`, asks B itself before any
    # line (`protected_send_refusal`, the set read now), beside guard 13c's ask at the
    # decision; the bounce's own repair and confirm of what its batch changed are not refused,
    # as the pipeline's rollback is not. A session naming no interface has none to ask about.
    ("modules/heal/bounce.py", "held_send"): (
        "protected_send_refusal", ("modules/heal/bounce.py", "protected_send_refusal")),
}

#: Sends that can change no protected kind (no interface, VLAN, prefix, address or flow), each
#: with why. A send here that starts to change one moves to GUARDED.
CHANGES_NO_PROTECTED_KIND = {
    ("modules/commands.py", "_run"): "the one send of a command its caller chose: the reads, "
                                     "Tier 2's clears and the OSPF reset (each declared below "
                                     "by its caller); request text reaches it only as an "
                                     "allowlisted read (tests/test_device_text_is_refused.py)",
    ("modules/device_reload.py", "reload_device"): "a reload changes no configuration (its "
                                                   "planned-restart window is its own rule)",
    ("modules/heal/propose.py", "reset"): "an OSPF process reset names no interface, VLAN or "
                                          "flow, and changes no configuration",
    ("modules/nsot/credential_rotation.py", "push_rotation"): "an account's secret, never an "
                                                              "interface, VLAN or flow",
    ("modules/nsot/onboard.py", "persist_on_device"): "write memory saves what is running and "
                                                      "changes nothing",
    ("modules/nsot/onboard.py", "remove_rw_communities"): "SNMP read-write communities only",
    ("modules/nsot/onboard.py", "send_profile_program"): "the monitoring profile's SNMP, "
                                                         "logging and NTP lines at onboarding",
    ("modules/nsot/privileged.py", "apply"): "Tier 2's clears (counters, ARP, logging, OSPF "
                                             "processes): no configuration changes",
    ("modules/nsot/privileged.py", "run_clear"): "a BGP session clear: no configuration changes",
    ("scripts/nmas-removal-probe", "main"): "a measured probe the operator runs on a staged "
                                            "device, outside the product",
    ("scripts/nmas-tier2-probe", "measure"): "a measured probe the operator runs, outside the "
                                             "product",
    # C4463: the configure-replace probe, outside the product: it copies the device's own
    # running configuration to its own file, and replaces running onto that copy, so the only
    # lines a replace changes are its own two documentation-address host lines (checked after
    # each replace against the running configuration read before; anything else is named).
    # C4469: its sends moved with the code into Restore intent's module. Its replace's held
    # line (`send_wait`) is GUARDED above, Restore's run asking B first; the copy stays here.
    ("modules/nsot/restore_intent.py", "copy_to"): "a copy to a Mercury file on the device's "
                                                   "own file system (running's, the rollback "
                                                   "file, or Restore's file from Mercury's "
                                                   "responder): no configuration changes",
    # The probe's one home since board R's R8: Credentials' Probe… and its command line both run
    # it (the declaration moved with the code, its words unchanged but for where it runs).
    # C2782: the pipeline's rollback sends the undo `deploy.rollback_commands` builds from this
    # run's own pre-change read, of the lines this run's push sent (`_stage_rollback`), and that
    # push asked B at stage 5: a section the push could not change, its undo does not either.
    # It is never asked again, so a rollback is never refused while a device is half-changed.
    ("modules/pipeline.py", "_restore_config"): "the undo of this run's own push, which asked B "
                                                "at stage 5 (`_protected_refusals`): it puts "
                                                "back only the sections that push changed",
    ("modules/read_account_probe.py", "run"): "a measured probe, a person's confirmed "
                                                   "operation: commands expected refused, "
                                                   "answered only `end` and `n`, nothing "
                                                   "configured (C2657)",
}

#: Sends that can change a protected kind and do not ask B yet, each with the register row that
#: wires it in (CLAUDE.md: a known-gap list only shrinks; tests/ratchet_lists.py). Each keeps
#: its own older rule meanwhile, named.
GUARD_GAPS = {
}

#: Calls of a name the driver writes with whose receiver is not a controller driver, each with
#: what it is.
NOT_A_CONTROLLER = {
    ("modules/heal/act.py", "src.apply"): "self-healing's Cisco source (heal.act), a device op",
    ("modules/heal/propose.py", "src.apply"): "self-healing's Cisco source, a device op",
    ("modules/heal/dampening.py", "src.apply"): "the dampening proposal's Cisco source",
    ("modules/plan_engine.py", "kind.apply"): "a plan step's own operation (a DHCP "
                                              "reservation in Kea, an intent commit, Add "
                                              "device's Create), never a controller",
    # C3757 (path 2): a built-in command plan's declared apply (`catalog.PlanStep.apply`), the
    # command-plan runner on the deploy pipeline's engine, whose device send is the
    # pipeline's own push (`pipeline._push_via_netmiko`, CONFIG_TASKS), never a controller.
    ("modules/plan_engine.py", "step.apply"): "a built-in command plan's declared apply: the "
                                              "command-plan runner, a device op through the "
                                              "deploy pipeline, never a controller",
}

#: The one place an HTTP write may be made in the SDN, app and job code.
HTTP_CHANNEL = (DRIVER, "_http")
HTTP_VERBS = ("request", "post", "put", "patch", "delete")


def _parse(rel: str):
    """*rel*'s tree: the process's one parse of it (tests/source_index.py, C3594), read only."""
    return source_index.tree(os.path.join(ROOT, rel))


def _functions(tree) -> dict:
    return {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef,
                                                          ast.AsyncFunctionDef))}


def _calls(func) -> set:
    """The names *func* calls: ``f(...)`` as ``f``, ``m.f(...)`` as ``m.f`` and ``f``."""
    out = set()
    for node in ast.walk(func):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name):
                out.add(f.id)
            elif isinstance(f, ast.Attribute):
                out.add(f.attr)
                if isinstance(f.value, ast.Name):
                    out.add(f"{f.value.id}.{f.attr}")
    return out


def device_sends() -> set:
    """``{(file, module-level function)}`` holding a device send (C101's population)."""
    return {(rel, chain[-1].name) for rel, chain, _text, _line in _writer_sites() if chain}


def _driver_writes() -> set:
    """The ControllerDriver's public methods whose own body writes."""
    cls = next(n for n in _parse(DRIVER).body
               if isinstance(n, ast.ClassDef) and n.name == "ControllerDriver")
    out = set()
    for m in cls.body:
        if not isinstance(m, ast.FunctionDef) or m.name.startswith("_"):
            continue
        for node in ast.walk(m):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and \
                    isinstance(node.func.value, ast.Name) and node.func.value.id == "self":
                if node.func.attr in ("_write", "_apply") or (
                        node.func.attr == "_call" and node.args
                        and isinstance(node.args[0], ast.Constant)
                        and node.args[0].value == "apply"):
                    out.add(m.name)
    return out


def _module_aliases(tree) -> set:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {a.asname or a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            out |= {a.asname or a.name for a in node.names}
    return out


def _files(*dirs) -> list:
    files = tracked(*dirs, suffix=".py", root=ROOT)
    return [os.path.relpath(f if os.path.isabs(f) else os.path.join(ROOT, f), ROOT)
            for f in files]


def _enclosing(tree) -> dict:
    """node -> its module-level function's name."""
    out = {}
    for func in _functions(tree).values():
        for node in ast.walk(func):
            out[node] = func.name
    return out


def controller_sends() -> set:
    """``{(file, module-level function, receiver.method)}``: each call of a driver write."""
    writes = _driver_writes()
    out = set()
    for rel in ["app.py"] + _files("modules", "routes"):
        if rel == DRIVER:
            continue
        tree = _parse(rel)
        aliases, owner = _module_aliases(tree), _enclosing(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in writes):
                continue
            recv = node.func.value
            if isinstance(recv, ast.Name) and recv.id in aliases:
                continue                              # a module's own function, not a driver
            said = f"{recv.id if isinstance(recv, ast.Name) else '?'}.{node.func.attr}"
            out.add((rel, owner.get(node, "<module>"), said))
    return out


def http_writes() -> set:
    """``{(file, module-level function)}`` making an HTTP write in the SDN, app and job code."""
    out = set()
    for rel in _files("modules/sdn", "modules/apps", "modules/jobs"):
        tree = _parse(rel)
        owner = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for m in node.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        for sub in ast.walk(m):
                            owner[sub] = m.name
        owner.update(_enclosing(tree))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and \
                    node.func.attr in HTTP_VERBS and not (
                        isinstance(node.func.value, ast.Name)
                        and node.func.value.id in ("requests_mock",)):
                recv = node.func.value
                if isinstance(recv, ast.Name) and recv.id in ("os", "shutil", "dict", "self"):
                    continue
                out.add((rel, owner.get(node, "<module>")))
    return out


def _asks_protected(rel: str, func: str) -> bool:
    calls = _calls(_functions(_parse(rel))[func])
    return any(c.startswith("protected.") for c in calls)


def _reaches(rel: str, sender: str, planner: str) -> list:
    """Why *sender* in *rel* does not run after *planner*, or ``[]``: it calls the planner,
    or every function of its module calling it does, or (a staged run's) every way to it
    starts at a stage its run puts after the planner's (`_after_stage`)."""
    funcs = _functions(_parse(rel))
    if planner in _calls(funcs[sender]):
        return []
    callers = [n for n, f in funcs.items() if n != sender and sender in _calls(f)]
    if not callers:
        return [f"{rel}:{sender} calls no {planner} and nothing in its module calls it"]
    why = [f"{rel}:{c} calls {sender} without calling {planner}" for c in callers
           if planner not in _calls(funcs[c])]
    if not why:
        return []
    after = _after_stage(rel, sender, planner)
    return why + after if after else []


def _stages(tree) -> list:
    """The stage functions a run's ``_handlers`` list names, in the order the run calls them
    (the deploy pipeline's `Pipeline.run`), or ``[]`` when the module has none."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.List) and any(
                isinstance(t, ast.Name) and t.id == "_handlers" for t in node.targets):
            return [e.id for e in node.value.elts if isinstance(e, ast.Name)]
    return []


def _on_failure(tree) -> dict:
    """``{stage name: what the run does when it fails}`` from the module's ``_STAGE_TABLE``
    (the deploy pipeline's ``[("config_diff", "abort"), ...]``), or ``{}``."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(
                getattr(node, "value", None), ast.List) and any(
                isinstance(t, ast.Name) and t.id == "_STAGE_TABLE"
                for t in (node.targets if isinstance(node, ast.Assign) else [node.target])):
            return {e.elts[0].value: e.elts[1].value for e in node.value.elts
                    if isinstance(e, ast.Tuple) and len(e.elts) == 2
                    and all(isinstance(x, ast.Constant) for x in e.elts)}
    return {}


def _after_stage(rel: str, sender: str, planner: str, tree=None) -> list:
    """Why *sender* is not reached only through stages after *planner*, or ``[]``: *planner*
    is a stage of the module's run (`_stages`) whose failure aborts it (``_STAGE_TABLE``, the
    stage's name without ``_stage_``), every module function reaching *sender* (calling it,
    or calling one that does) is reached only from stages the run puts after the planner, and
    no other code of the module (a class's method, the module's own statements) calls any of
    them. *tree*: the module parsed, for a planted module (`_parse(rel)` by default)."""
    tree = tree or _parse(rel)
    funcs, order = _functions(tree), _stages(tree)
    if planner not in order:
        return [f"{rel}:{planner} is not a stage of the module's run"]
    stage = planner.removeprefix("_stage_")
    if _on_failure(tree).get(stage) != "abort":
        return [f"{rel}: the run does not stop when {stage} fails "
                f"({_on_failure(tree).get(stage)!r} in _STAGE_TABLE)"]
    reach, todo = set(), [sender]
    while todo:
        name = todo.pop()
        for n, f in funcs.items():
            if n not in reach and n != sender and name in _calls(f):
                reach.add(n)
                todo.append(n)
    roots = sorted(n for n in reach if not any(n in _calls(f) for m, f in funcs.items()
                                               if m != n))
    why = [f"{rel}:{r} reaches {sender} and is not a stage after {planner}" for r in roots
           if r not in order or order.index(r) <= order.index(planner)]
    outside = set(reach | {sender})
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        called = _calls(node) & outside
        why += [f"{rel}: code outside its functions calls {c}" for c in sorted(called)]
    return why or ([] if roots else [f"{rel}:{sender} is reached from no stage"])


# --------------------------------------------------------------------------- the scan

def test_every_device_send_is_guarded_declared_or_a_named_gap():
    found = device_sends()
    assert len(found) >= 12, f"the device-send scan found {len(found)}: too few to trust"
    known = set(GUARDED) | set(CHANGES_NO_PROTECTED_KIND) | set(GUARD_GAPS)
    unknown = sorted(found - known)
    assert not unknown, ("these functions send to a device and neither ask B "
                         "(modules/protected.py) nor are declared: " + ", ".join(
                             f"{f}:{n}" for f, n in unknown))
    gone = sorted(k for k in set(CHANGES_NO_PROTECTED_KIND) | set(GUARD_GAPS) if k not in found)
    assert not gone, f"declared senders the scan no longer finds (remove them): {gone}"


def test_every_controller_send_is_guarded_or_not_a_controller():
    found = controller_sends()
    assert len(found) >= 2, f"the controller-send scan found {len(found)}: too few to trust"
    for rel, func, said in sorted(found):
        if (rel, said) in NOT_A_CONTROLLER:
            continue
        assert (rel, func) in GUARDED, (
            f"{rel}:{func} sends to a controller ({said}) and does not ask B "
            "(modules/protected.py)")
    gone = sorted(k for k in NOT_A_CONTROLLER if not any((r, s) == k for r, _f, s in found))
    assert not gone, f"declared receivers the scan no longer finds (remove them): {gone}"


def test_http_writes_in_sdn_and_app_code_are_only_the_driver_s_channel():
    found = http_writes()
    assert HTTP_CHANNEL in found, "the scan does not find the driver's own channel"
    assert found == {HTTP_CHANNEL}, (
        "an HTTP write outside ControllerDriver._http in the SDN, app or job code (an app "
        "endpoint's push, say) must go through the guarded path: "
        f"{sorted(found - {HTTP_CHANNEL})}")


@pytest.mark.parametrize("sender", sorted(GUARDED), ids=lambda s: f"{s[0]}:{s[1]}")
def test_each_guarded_send_runs_after_a_planner_that_asks_b(sender):
    planner, (guard_file, guard) = GUARDED[sender]
    assert _reaches(sender[0], sender[1], planner) == []
    chain = _calls(_functions(_parse(sender[0]))[planner])
    assert guard_file == sender[0] and guard == planner or guard in chain, (
        f"{sender[0]}:{planner} does not call {guard_file}:{guard}")
    assert _asks_protected(guard_file, guard), f"{guard_file}:{guard} asks nothing of B"


#: A staged run, planted: stage `_stage_plan` asks first, `_stage_send` sends after it.
_RUN = '''
_STAGE_TABLE: list = [("plan", "{on_failure}"), ("send", "rollback")]

def _stage_plan(ctx):
    ask(ctx)

def _stage_send(ctx):
    _push(ctx)

def _push(ctx):
    conn.send_config_set(ctx)

{extra}

class Runner:
    def run(self):
        _handlers = [{handlers}]
        {method}
'''


@pytest.mark.parametrize("on_failure, handlers, extra, method, said", [
    ("continue", "_stage_plan, _stage_send", "", "pass", "does not stop when plan fails"),
    ("abort", "_stage_send, _stage_plan", "", "pass", "is not a stage after _stage_plan"),
    ("abort", "_stage_plan, _stage_send", "def later(ctx):\n    _push(ctx)", "pass",
     "planted.py:later reaches _push"),
    ("abort", "_stage_plan, _stage_send", "", "_push(self)", "code outside its functions"),
    ("abort", "_stage_send", "", "pass", "_stage_plan is not a stage"),
], ids=["no-abort", "before", "another-root", "a-method", "no-planner"])
def test_a_staged_reach_that_does_not_hold_is_found(on_failure, handlers, extra, method, said):
    """C2782's stage-order reach (`_after_stage`) shown able to fail: each way a send could be
    reached other than after an aborting planner stage is named."""
    tree = ast.parse(_RUN.format(on_failure=on_failure, handlers=handlers, extra=extra,
                                 method=method))
    why = _after_stage("planted.py", "_push", "_stage_plan", tree=tree)
    assert any(said in w for w in why), why


def test_a_staged_reach_that_holds_passes():
    tree = ast.parse(_RUN.format(on_failure="abort", handlers="_stage_plan, _stage_send",
                                 extra="", method="pass"))
    assert _after_stage("planted.py", "_push", "_stage_plan", tree=tree) == []


def test_each_gap_names_its_row():
    """Each gap opens with a register row's number, and that row is in the register (open or
    closed): a placeholder or a typed number no row holds is not a row."""
    with open(os.path.join(ROOT, "docs", "OPEN_FINDINGS.md"), encoding="utf-8") as fh:
        rows = set(re.findall(r"^\| (C\d{4}) \|", fh.read(), re.M))
    assert len(rows) >= 1000, f"the register's rows read: {len(rows)}, too few to trust"
    for sender, why in GUARD_GAPS.items():
        rid = why.split()[0]
        assert re.fullmatch(r"C\d{4}", rid) and rid in rows, (
            f"{sender}'s gap names no register row: {why!r}")


# --------------------------------------------------------------------------- shown able to fail

PLANTED_DEVICE = '''
def sneak(conn):
    conn.send_config_set(["interface Management1", "shutdown"])
'''

PLANTED_CONTROLLER = '''
def sneak(made):
    drv = made["driver"]
    return drv.add_flow(1, {"match": {}})
'''

PLANTED_HTTP = '''
import requests
def push(url, body):
    return requests.post(url, json=body)
'''


def _planted(tmp_path, monkeypatch, rel, text):
    path = tmp_path / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    me = sys.modules[__name__]
    real_parse, real_files = me._parse, me._files

    def parse(r):
        return ast.parse(text) if r == rel else real_parse(r)

    def files(*dirs):
        return real_files(*dirs) + [rel]
    monkeypatch.setattr(me, "_parse", parse)
    monkeypatch.setattr(me, "_files", files)


def test_a_planted_controller_sender_is_found(tmp_path, monkeypatch):
    _planted(tmp_path, monkeypatch, "modules/sdn/planted_writer.py", PLANTED_CONTROLLER)
    assert ("modules/sdn/planted_writer.py", "sneak", "drv.add_flow") in controller_sends()
    with pytest.raises(AssertionError, match="planted_writer.py:sneak sends to a controller"):
        test_every_controller_send_is_guarded_or_not_a_controller()


def test_a_planted_http_write_is_found(tmp_path, monkeypatch):
    _planted(tmp_path, monkeypatch, "modules/apps/planted_push.py", PLANTED_HTTP)
    assert ("modules/apps/planted_push.py", "push") in http_writes()
    with pytest.raises(AssertionError, match="planted_push"):
        test_http_writes_in_sdn_and_app_code_are_only_the_driver_s_channel()


def test_a_planted_device_sender_is_found(monkeypatch):
    me = sys.modules[__name__]
    real = me.device_sends
    monkeypatch.setattr(me, "device_sends",
                        lambda: real() | {("modules/planted.py", "sneak")})
    with pytest.raises(AssertionError, match="modules/planted.py:sneak"):
        me.test_every_device_send_is_guarded_declared_or_a_named_gap()


def test_a_planner_that_stops_asking_b_is_found(monkeypatch):
    me = sys.modules[__name__]
    real = me._asks_protected
    monkeypatch.setattr(me, "_asks_protected",
                        lambda rel, func: False if func == "plan" else real(rel, func))
    with pytest.raises(AssertionError, match="asks nothing of B"):
        test_each_guarded_send_runs_after_a_planner_that_asks_b(
            ("modules/sdn/flow_ops.py", "_send"))
