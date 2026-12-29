"""A controller app's gate: ONE verdict on an app's folder, which `mercury app check` and an
app's Publish call (the SDN platform design rev. 6, section 11a, item 3, and revision 7,
section 11c.6; T24: the two cannot drift, because there is one function).

**It runs no app code in Mercury's own process** (C2635, the operator, 2026-11-07): an app is
a Ryu controller app, not a job, and its tests run in the container harness, never in
Mercury's job sandbox. The checks,
in order (`APP_CHECKS`, the job gate's names with two around them):
1. `manifest`: `manifest.yml` is valid (`modules/apps/manifest.load_manifest`), its `name` is
   the spec card's, the card's `kind` is `app`, and every test it names is a `test_*.py` file
   at the folder's root or in its `tests/` subfolder (C2636, `runner.test_location_problem`),
   and present. Passed, it lists each network destination the manifest declares (`egress`),
   for the reviewer;
2. `spec`: the spec card, as the job gate reads it;
3. `static`: the APP allowlist (`modules/apps/allowlist.py`), not the job's: every module and
   test parsed as the controller's MEASURED Python (*python*: the network's record,
   `modules/sdn/controller_runtime.target`, which the CLI's `--network` and Publish pass) and
   walked, refusing grammar and standard-library names that version lacks; passed, it lists
   each egress call it read and the version it checked against, with where that was
   measured. A version not known (none recorded, unreadable, no network named) is "can't
   tell", and the check FAILS on it, never passes and never assumes one;
4. `tests`: the manifest's listed tests run in the container harness on the controller's
   Python, and the app is started as ryu-manager loads it, by `modules/apps/test_run.run`,
   the run Publish's Run its tests makes (`publish_op.run_tests`; C2728). It runs only once
   `manifest` and `static` pass (`static` passes only on a known Python), and passes only on
   that run's ``ok``; docker absent or its image not built fails it, naming which;
7. `mutation`: once `tests` passed, every mutant of the app's modules (the job gate's
   engine, `modules/jobs/mutate.generate`, its changed lines first) runs the manifest's tests
   in its own container, from a copy of the folder holding that one mutated module, by the
   same `test_run.run` (no start: the step measures the tests), `MUTANT_WORKERS` containers
   at once (`fanout.read_each`). A run that failed a test or errored is killed, one that
   passed survived, one past its bound stopped; the step passes when every mutant ran to an
   outcome (the decision of 2026-12-29, docs/STANDING_APPROVAL_LOG.md: every mutant run, no
   ceiling, since a real app has 60 to 1,484);
8. `survivors`: the job gate's rule (`job_gate.report_checks`): each survivor killed by a
   new test, or marked equivalent by a person;
9. `reconcile`: the harness does not run an app's reconcile test yet, so it says so
   (`HARNESS_NOT_RUN`) and fails. A check not run is not passed, so an app's verdict cannot
   pass before then: a pass without it would be a wrong thing looking right;
5. `examples` and 6. `asserts`: the job gate's, read from the source (`@covers` and the
   asserts), over the app's tests wherever they sit.
"""

import ast
import logging
import os
import shutil
import tempfile
import time
import types

from modules import fanout
from modules.apps import allowlist, python_versions, test_run
from modules.apps.manifest import MANIFEST, load_manifest
from modules.discovery import PYTHON_READ
from modules.jobs import gate as job_gate, mutate, runner, spec as spec_card
from modules.jobs.base import ContractError

#: The job gate's checks but `meta`: an app declares no `JobMeta` (it is a Ryu app), and its card's
#: name is compared by `manifest` (C2628).
APP_CHECKS = ("manifest",) + tuple(c for c in job_gate.CHECKS if c != "meta") + ("reconcile",)
#: The checks that need the app's code run, and what each says until the harness runs it.
HARNESS_CHECKS = ("reconcile",)
HARNESS_NOT_RUN = ("not run: the container harness runs an app's tests and its mutants but "
                   "not yet its reconcile test")
#: How many mutants' containers run at once. Measured 2026-12-29 on the laptop, four at once:
#: dns_blacklist's 1,484 mutants in 876 s (0.59 s a mutant; each run about 2.4 s side by side,
#: 2 of them past `test_run.BOUND_S`), of_versions' 60 in 34 s. Four containers of the app test
#: image sit well inside a laptop's or the host's memory (each under the harness's limits).
MUTANT_WORKERS = 4
#: The step's bound, per mutant: about 2.5 times the 0.59 s a mutant measured above, four at
#: once (dns_blacklist's step bounded at about 37 minutes against its 14.6 measured).
STEP_S_PER_MUTANT = 1.5
#: The words a timed-out run's error starts with (`test_run.run`'s bound): such a mutant is
#: stopped, never a survivor.
_PAST_BOUND = "the test run passed its bound of "

RULES = {
    "manifest": f"{MANIFEST} is valid, names the app the spec card names, lists each test as "
                "a test_*.py file at the folder's root or in tests/, and declares every "
                "network destination the app reaches (egress), which the check lists.",
    **{k: v for k, v in job_gate.RULES.items() if k in APP_CHECKS},
    "static": "Every module and test of the app parses as the Python its network's controller "
              "runs apps on, as measured and recorded for the network (never assumed), uses "
              "no grammar, module or name that version lacks as far as Mercury's tables of "
              "them reach (what no static read sees, such as a method of a value or a "
              "parenthesized with, is found by the app's tests run on that Python in the "
              "container harness), and "
              "passes the app allowlist: "
              "imports only of the app's own "
              f"modules, ryu, the app SDK ({allowlist.SDK}) and the standard library's data "
              f"modules (in tests, also pytest's raises and {allowlist.SDK_TESTING}'s covers, "
              "refused and fixtures); "
              "no network, process, file or interpreter module; the network reached only by "
              f"{allowlist.SDK}.egress, its destination a string literal the manifest "
              "declares; and the job allowlist's builtin, dunder and except rules.",
    "tests": "The tests the manifest lists pass in the container harness, on the "
             "controller's Python, and the app starts as ryu-manager loads it; never in the "
             "job sandbox.",
    "mutation": "The app's code is mutated (the job gate's operators) and every mutant's "
                "tests run in the container harness, on the controller's Python.",
    "survivors": "Every mutant the app's tests did not notice is killed by a new test, or "
                 "marked equivalent by the reviewer, a person, with a reason.",
    "reconcile": "The reconcile test (T16) passes in the container harness: the app is "
                 "connected, disconnected and reconnected with another owner's flows, and "
                 "adds or removes only the difference.",
}
#: What clears a check the harness runs, until it is installed.
HARNESS_ACTION = ("Nothing an author can do yet: Mercury does not run an app's reconcile test "
                  "in the container harness, and until it does, the app's verdict cannot "
                  "pass.")
#: What clears an incomplete mutation step.
MUTATION_ACTION = ("Run `mercury app check` again once docker answers (each mutant not run "
                   "names why); a mutant stopped at its bound is not a survivor.")
#: The `tests` check when its caller gave no docker seam: only `scripts/mercury` starts a
#: container, so no other caller (a test of the gate) reaches docker by accident.
TESTS_NOT_ASKED = ("not run: this check was asked for no container run (`mercury app check` "
                   "asks for one)")
#: What clears a failed `tests` check.
TESTS_ACTION = ("Make each failed test pass, and the app start (the output names what stopped "
                "it), on the controller's Python; the run needs docker and the harness's app "
                "test image on this machine (`scripts/nmas-harness up --python <version>` "
                "builds it).")
ACTIONS = {
    "manifest": f"Correct each field named in {MANIFEST}.",
    **{k: v for k, v in job_gate.ACTIONS.items() if k in APP_CHECKS},
    "static": f"Remove each use named: an app imports ryu, {allowlist.SDK} and the standard "
              "library's data modules, and reaches the network only by "
              f"{allowlist.SDK}.egress(\"<a destination {MANIFEST} declares>\", ...).",
    "tests": TESTS_ACTION,
    "mutation": MUTATION_ACTION,
    "survivors": job_gate.ACTIONS["survivors"],
    **{name: HARNESS_ACTION for name in HARNESS_CHECKS},
}
#: What clears a `static` check that cannot tell which Python to check against.
PYTHON_ACTION = ("Name the app's network (`mercury app check <folder> --network <network>`). "
                 "Its controller's Python is the network's record, measured by the controller "
                 f"host's interpreter read (`{PYTHON_READ}`); a network whose record holds "
                 "none cannot be checked until that read records it.")


def _manifest_check(folder: str):
    """`(manifest or None, the manifest check)`."""
    try:
        manifest = load_manifest(folder)
    except ContractError as exc:
        return None, job_gate.Check("manifest", False, f"{MANIFEST} is refused",
                                    ACTIONS["manifest"], tuple(exc.problems))
    problems = []
    try:
        card = spec_card.load_spec(folder)
    except ContractError:
        card = None                         # the spec check names its problems
    if card is not None:
        if card.kind != "app":
            problems.append(f"{spec_card.SPEC}'s kind is {card.kind!r}, and an app's card says "
                            "kind: app")
        if card.name != manifest.name:
            problems.append(f"{MANIFEST}'s name {manifest.name!r} is not {spec_card.SPEC}'s "
                            f"{card.name!r}: one app, one name")
    for test in manifest.tests:
        where = runner.test_location_problem(test)
        if where:
            problems.append(f"tests: {where}")
        elif not os.path.isfile(os.path.join(folder, *test.split("/"))):
            problems.append(f"tests: {test!r} is not in the folder")
    if problems:
        return manifest, job_gate.Check("manifest", False, f"{len(problems)} problems with "
                                                           f"{MANIFEST}", ACTIONS["manifest"],
                                        tuple(problems))
    egress = tuple(e.words() for e in manifest.egress) or (
        "egress: none declared, so the app reaches no network destination of its own",)
    return manifest, job_gate.Check("manifest", True, f"{MANIFEST}: {manifest.name} "
                                                      f"{manifest.version}, "
                                                      f"{len(manifest.egress)} egress "
                                                      "destinations", "", egress)


def _harness(name: str) -> job_gate.Check:
    return job_gate.Check(name, False, HARNESS_NOT_RUN, ACTIONS[name])


def _static_check(sources, manifest, python):
    found = allowlist.check(sources, manifest.egress_names() if manifest is not None else None,
                            python=python)
    if found.python:
        # Can't tell: the version-dependent checks could not run, so the check fails on that,
        # and names whatever else the walk refused.
        action = PYTHON_ACTION + (f" Then: {ACTIONS['static']}" if found.problems else "")
        return job_gate.Check("static", False, found.python, action, tuple(found.problems))
    if found.problems:
        return job_gate.Check("static", False, f"{len(found.problems)} uses refused",
                              ACTIONS["static"], tuple(found.problems)
                              + (f"checked against {found.target.words}",))
    version = ".".join(str(n) for n in found.target.version)
    if found.target.provisional:
        version += " (provisional)"
    return job_gate.Check("static", True, f"{len(sources.job)} modules and "
                                          f"{len(sources.tests)} test files allowed on Python "
                                          f"{version}, {len(found.egress)} egress calls", "",
                          tuple(found.egress) + (f"checked against {found.target.words}",))


def _tests_check(folder: str, manifest, python, by_name: dict,
                 docker_runner=None) -> job_gate.Check:
    """The `tests` check: the manifest's tests run, and the app started, in the container
    harness on *python* (`test_run.run`, as Publish's Run its tests; C2728), once `manifest`
    and `static` passed. *docker_runner* is test_run's docker seam (`test_run.default_runner`
    from `scripts/mercury`); None runs nothing, and the check says so."""
    for first in ("manifest", "static"):
        if not by_name[first].passed:
            return job_gate.not_run("tests", f"the {first} check did not pass, and no app code "
                                             "runs until it does", first)
    if docker_runner is None:
        return job_gate.Check("tests", False, TESTS_NOT_ASKED, TESTS_ACTION)
    version = ".".join(str(n) for n in python_versions.as_target(python).version[:2])
    kw = {"tests": list(manifest.tests), "timeout_s": test_run.BOUND_S,
          "boot": f"{manifest.name}.py"}
    got = test_run.run(folder, version, runner=docker_runner, **kw)
    seen = got.get("python_seen") or version
    if got.get("ok"):
        return job_gate.Check("tests", True, f"{got['passed']} tests passed on Python {seen}, "
                                             f"and the app started", "",
                              tuple(w for w in (got.get("start_words"),) if w))
    counts = (f"{got.get('passed', 0)} passed, {got.get('failed', 0)} failed, "
              f"{got.get('errors', 0)} errors, {got.get('skipped', 0)} skipped")
    summary = got.get("error") or f"its tests did not pass on Python {seen}: {counts}"
    details = [counts] if got.get("error") else []
    tail = [line for line in (got.get("output") or "").splitlines() if line.strip()][-12:]
    return job_gate.Check("tests", False, summary[:300], TESTS_ACTION,
                          tuple(details + tail))


def _mutant_result(mutant, got: dict, seconds: float) -> "mutate.MutantResult":
    """One mutant's outcome from its container run's answer *got*."""
    if got.get("ok"):
        return mutate.MutantResult(mutant, "survived", seconds)
    if (got.get("failed") or 0) + (got.get("errors") or 0):
        return mutate.MutantResult(mutant, "killed", seconds)
    error = got.get("error") or "the run answered nothing"
    if error.startswith(_PAST_BOUND):
        return mutate.MutantResult(mutant, "stopped", seconds, message=error)
    return mutate.MutantResult(mutant, "not run", seconds, message=error)


def _mutation_checks(folder: str, manifest, python, sources, by_name: dict, marks,
                     changed_lines, docker_runner) -> list:
    """`[mutation, survivors]`: every mutant's tests run in its own container (see the
    module's docstring), once `tests` passed."""
    if not by_name["tests"].passed:
        why = "the tests did not pass on the unmutated code, or were not run"
        return [job_gate.not_run("mutation", why, "tests"),
                job_gate.not_run("survivors", why, "tests")]
    prepared = types.SimpleNamespace(
        sources=sources, trees={m: ast.parse(t) for m, t in sources.job.items()})
    generated = mutate.generate(prepared, changed_lines, with_source=True)
    version = ".".join(str(n) for n in python_versions.as_target(python).version[:2])
    tests = list(manifest.tests)
    step_bound = STEP_S_PER_MUTANT * max(len(generated.mutants), 1)
    started = time.monotonic()
    fired = []

    def one(mutant):
        if time.monotonic() - started > step_bound:
            fired.append(f"the step's bound of {step_bound:g} s fired")
            return mutate.MutantResult(mutant, "not run", message=fired[-1])
        with tempfile.TemporaryDirectory(prefix="nmas-app-mutant-") as root:
            copy = os.path.join(root, os.path.basename(os.path.normpath(folder)))
            shutil.copytree(folder, copy, ignore=shutil.ignore_patterns("__pycache__"))
            with open(os.path.join(copy, mutant.file), "w", encoding="utf-8") as fh:
                fh.write(mutant.source + "\n")
            at = time.monotonic()
            got = test_run.run(copy, version, tests=tests, timeout_s=test_run.BOUND_S,
                               runner=docker_runner)
            return _mutant_result(mutant, got, time.monotonic() - at)

    quiet = logging.getLogger(test_run.__name__)
    level = quiet.level
    quiet.setLevel(logging.ERROR)           # a killed mutant's run is not a warning
    try:
        answers = fanout.read_each(one, generated.mutants, name="app-mutant",
                                   max_workers=MUTANT_WORKERS)
    finally:
        quiet.setLevel(level)
    results = [a if isinstance(a, mutate.MutantResult) else
               mutate.MutantResult(m, "not run", message=f"its run raised {a.error}")
               for m, a in zip(generated.mutants, answers)]
    report = mutate.Report(results, 0.0, test_run.BOUND_S, step_bound,
                           time.monotonic() - started, generated.uncounted,
                           generated.by_operator, ceiling=len(results),
                           step_fired=fired[0] if fired else None)
    return job_gate.report_checks(report, marks, MUTATION_ACTION)


def check(folder, *, python=None, marks=(), changed_lines: dict = None,
          docker_runner=None) -> job_gate.Verdict:
    """The app gate's verdict on *folder* (see the module's docstring). *python* is the
    controller's Python to check against (`python_versions.as_target`'s: the network's
    `controller_runtime.target`, or `(3, 5)`); None, the default, is not known, so `static`
    says "can't tell" and fails. *marks* and *changed_lines* are the job gate's, kept for
    Publish's one call: they are the mutation step's (`survivors` reads *marks*).
    *docker_runner* is `test_run.run`'s docker seam, for the `tests` and `mutation` checks."""
    folder = str(folder)
    manifest, manifest_check = _manifest_check(folder)
    card, spec = job_gate.spec_check(folder)
    by_name = {"manifest": manifest_check, "spec": spec}
    try:
        sources = runner.load_sources(folder)
    except ContractError as exc:
        by_name["static"] = job_gate.Check("static", False, "the folder is refused",
                                           job_gate.FOLDER_ACTION, tuple(exc.problems))
        why = "the folder's files are refused"
        for name in ("examples", "asserts"):
            by_name[name] = job_gate.not_run(name, why, "static")
    else:
        by_name["static"] = _static_check(sources, manifest, python)
        tests = []
        for file, tree in job_gate.parsed_tests(sources).items():
            found, _problems = runner.collect(tree, file)
            tests.extend(found)
        by_name["examples"] = job_gate.examples_check(card, tests)
        by_name["asserts"] = job_gate.asserts_check(sources, len(tests))
    by_name["tests"] = _tests_check(folder, manifest, python, by_name, docker_runner)
    # `tests` passes only after `static`, so the folder's sources were read.
    by_name["mutation"], by_name["survivors"] = _mutation_checks(
        folder, manifest, python, sources if by_name["tests"].passed else None, by_name,
        marks, changed_lines, docker_runner)
    for name in HARNESS_CHECKS:
        by_name[name] = _harness(name)
    return job_gate.Verdict(folder, [by_name[name] for name in APP_CHECKS], {})
