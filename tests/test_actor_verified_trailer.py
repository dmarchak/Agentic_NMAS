"""P.3 step 10 (register D10): every commit that names an Actor says how that
actor was established, in an ``Actor-Verified:`` trailer.

Before c5a34c1, fourteen routes recorded ``data.get("actor", "user")``, a name
the client typed, so a commit's ``Actor:`` was whatever the request body said.
After it, the actor is the verified one. The two look identical in git, and a
commit's DATE cannot tell them apart, because the host ran old code for a day
after the fix was pushed. So the trailer is written by the code that knows,
at the moment of the commit:

- ``access``: in a request whose gate verified this same actor;
- ``host-shell``: a CLI on the host, where SSH to the host authenticated it;
- ``none``: anything else (the app's background threads, a request whose
  recorded actor is not the verified one).
"""

from tests.test_capture import run_capture_preview
from tests import capture_core
from tests import source_index
import ast
import pathlib
import subprocess

import pytest
from flask import Flask, g

from modules import identity, route_gates
from modules.identity import Identity
from modules.nsot import repo as R

#: C1522: its tests write reader stores, or wake readers that do; each test keeps them
#: in its own folder.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _person(actor="ops@example.com"):
    return Identity(actor=actor, email=actor, kind="person", verified=True,
                    peer_trusted=True, verification="access")


@pytest.fixture
def cli(monkeypatch):
    monkeypatch.setattr(route_gates, "_installed", False)


@pytest.fixture
def app_process(monkeypatch):
    monkeypatch.setattr(route_gates, "_installed", True)


class TestTheVerdict:
    def test_a_request_verified_as_this_actor_is_access(self):
        with Flask(__name__).test_request_context("/"):
            g.nmas_identity = _person()
            assert identity.actor_verification("ops@example.com") == "access"

    def test_a_request_verified_as_SOMEONE_ELSE_is_none(self):
        """The case the trailer exists for: a body-supplied name beside a gate
        that verified a different one."""
        with Flask(__name__).test_request_context("/"):
            g.nmas_identity = _person()
            assert identity.actor_verification("user") == "none"

    def test_an_unverified_request_is_none(self):
        with Flask(__name__).test_request_context("/"):
            assert identity.actor_verification("unauthenticated") == "none"
            g.nmas_identity = Identity(actor=identity.UNVERIFIED, email="",
                                       kind="", verified=True, verification="access")
            assert identity.actor_verification(identity.UNVERIFIED) == "none"

    def test_a_cli_is_host_shell(self, cli):
        assert identity.actor_verification("operator") == "host-shell"

    def test_the_apps_own_threads_are_none(self, app_process):
        """The app process outside a request (the drift scheduler, a hook) is
        not a host shell: nobody logged in to run it."""
        assert identity.actor_verification("ai-agent") == "none"

    def test_every_job_carries_the_person_who_started_it(self, app_process, monkeypatch):
        """C686: Save All ran as a job whose thread carried no identity, so its commits read
        "none" though a verified person confirmed it (three on the host, 2026-10-09). Every
        job started inside a gated request now carries that person; one started outside a
        request carries nothing."""
        from modules.nsot import capture_job
        monkeypatch.setattr(capture_job, "_announce", lambda job_id, ok: None)

        def work(job_id):
            return identity.actor_verification("ops@example.com")

        with Flask(__name__).test_request_context("/"):
            g.nmas_identity = _person()
            inside = capture_job.start("Lab", "a save", "ops@example.com", work, kind="save")
        outside = capture_job.start("Lab", "a save", "ops@example.com", work, kind="save")
        for job_id, want in ((inside, "access"), (outside, "none")):
            assert capture_job.wait(job_id, 10)
            assert capture_job.get(job_id)["payload"] == want, job_id

    def test_a_job_on_a_confirmed_policy_is_policy_for_its_setter_alone(self, app_process):
        """Board H, H4: an automatic heal acts on a policy a verified person confirmed by its
        fingerprint, so its commits name that person and say ``policy``: true, and saying
        more than ``none``. Anyone else named there, or a policy with no fingerprint, is
        ``none``; once the job's block ends, nothing is carried."""
        with identity.carried_policy("ops@example.com", "fp-1"):
            assert identity.actor_verification("ops@example.com") == "policy"
            assert identity.actor_verification("someone@example.com") == "none"
            assert identity.actor_verification(identity.UNVERIFIED) == "none"
            msg = R.with_actor_verification("golden: r1\n\nActor: ops@example.com\n")
            assert msg.endswith("Actor-Verified: policy\n")
        with identity.carried_policy("ops@example.com", ""):
            assert identity.actor_verification("ops@example.com") == "none"
        assert identity.actor_verification("ops@example.com") == "none"

    def test_install_marks_the_app_process(self, monkeypatch):
        monkeypatch.setattr(route_gates, "_installed", False)
        route_gates.install(Flask(__name__))
        assert route_gates.installed()


class TestTheMessage:
    def test_it_is_added_after_the_actor(self, cli):
        msg = "golden: r1\n\nSource: manual\nActor: operator\n"
        out = R.with_actor_verification(msg)
        assert out == msg + "Actor-Verified: host-shell\n"

    def test_a_message_without_a_trailing_newline(self, cli):
        out = R.with_actor_verification("x\n\nActor: operator")
        assert out.endswith("\nActor: operator\nActor-Verified: host-shell")

    def test_no_actor_no_trailer(self, cli):
        assert R.with_actor_verification("template: seed library") == "template: seed library"

    def test_a_message_that_already_says_is_unchanged(self, cli):
        msg = "x\n\nActor: a\nActor-Verified: access\n"
        assert R.with_actor_verification(msg) == msg


def _last_message(repo):
    return subprocess.run(["git", "-C", repo, "log", "-1", "--format=%B"],
                          capture_output=True, text=True, check=True).stdout


def _init(tmp_path):
    repo = str(tmp_path / "config_repo")
    R.init_repo(repo)
    return repo


class TestEveryCommitThroughTheChokePoint:
    def test_a_cli_commit_carries_host_shell(self, tmp_path, cli):
        repo = _init(tmp_path)
        (tmp_path / "config_repo" / "f").write_text("x\n")
        R.git(repo, "add", "f")
        rc, _, err = R.git(repo, "commit", "-m", "t\n\nSource: manual\nActor: operator\n")
        assert rc == 0, err
        assert "Actor-Verified: host-shell" in _last_message(repo)

    def test_a_request_commit_carries_access(self, tmp_path):
        repo = _init(tmp_path)
        (tmp_path / "config_repo" / "f").write_text("x\n")
        R.git(repo, "add", "f")
        with Flask(__name__).test_request_context("/"):
            g.nmas_identity = _person()
            R.git(repo, "commit", "-m", "t\n\nActor: ops@example.com\n")
        assert "Actor-Verified: access" in _last_message(repo)

    def test_save_golden_carries_it(self, tmp_path, monkeypatch, cli):
        """The busiest writer, driven whole rather than through git()."""
        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path / name))
        (tmp_path / "t").mkdir()
        out = R.save_golden("t", [R.GoldenItem("r1", "hostname r1\n", "192.0.2.1", platform="cisco_ios")],
                            source="manual", actor="operator", allow_new=True)
        assert out.get("ok"), out
        msg = _last_message(str(tmp_path / "t" / "config_repo"))
        assert "Actor: operator" in msg and "Actor-Verified: host-shell" in msg


def _commit_calls(path):
    """(function name, call) for every ``*git(..., "commit", ...)`` in a file."""
    for fn in source_index.nodes(path):        # one parse per file per run (C45)
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for call in ast.walk(fn):
            if not isinstance(call, ast.Call):
                continue
            f = call.func
            callee = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            # direct arguments only, or the elements of a command list: a
            # keyword such as kind="commit" is a label, not a git subcommand
            args = [e for a in call.args
                    for e in (a.elts if isinstance(a, (ast.List, ast.Tuple)) else [a])]
            consts = [a.value for a in args if isinstance(a, ast.Constant)]
            # a git transport: a *git* helper, or a command list naming git
            if "commit" in consts and ("git" in callee.lower() or "git" in consts):
                yield fn.name, callee


class TestNoWriterGoesAround:
    """A writer that commits through its own transport never gets the trailer.
    Population by proxy: this lists every commit call in modules/ and scripts/
    and requires each to be NSoT's git() or a named exception."""

    #: (file, function) → why it may commit without git(). Empty since C223
    #: (2026-09-29): every commit goes through `repo.commit()`, which calls
    #: git(), so config_git's first commit is no longer an exception.
    EXEMPT = {}

    def _all(self):
        files = [pathlib.Path(p) for p in source_index.tracked("modules", suffix=".py",
                                                                 root=ROOT)] + [
            p for p in (ROOT / "scripts").iterdir()
            if p.is_file() and (p.suffix == ".py" or b"python" in p.read_bytes()[:40])]
        for p in files:
            for fn, callee in _commit_calls(p):
                yield str(p.relative_to(ROOT)), fn, callee

    def test_the_scan_finds_something(self):
        # Since C223 the one commit call is `repo.commit()`'s own; the scan
        # must find it, or it finds nothing.
        found = list(self._all())
        assert ("modules/nsot/repo.py", "commit", "git") in found, found

    def test_every_commit_goes_through_git_or_is_named(self):
        bad = [(f, fn, c) for f, fn, c in self._all()
               if c != "git" and (f, fn) not in self.EXEMPT]
        assert not bad, bad

    def test_every_exemption_still_exists(self):
        """No ghosts: an exemption for a call that is gone is a gap waiting."""
        seen = {(f, fn) for f, fn, _ in self._all()}
        assert set(self.EXEMPT) <= seen, set(self.EXEMPT) - seen

    def test_the_manual_commit_is_gone(self):
        """The Git tab's manual commit committed whatever the index held,
        through its own transport, and the only thing that could be there was
        what a FAILED operation left staged (2026-09-27, register C104)."""
        import modules.config_git as cg
        assert not hasattr(cg, "commit_configs")
        assert not hasattr(cg, "has_staged_changes")


class TestAbandonNamesItsActor:
    def test_the_abandon_commit_carries_an_actor(self):
        """It committed with no Actor while holding one, so it would have been
        the only NSoT commit the trailer could not reach."""
        src = (ROOT / "modules" / "nsot" / "onboard.py").read_text(encoding="utf-8")
        i = src.index("onboarding withdrawn")
        assert "Actor: {actor" in src[i:i + 200]


# End to end (a gated route in the real app, the harness's verified person, the commit read
# back from git: the seam showing the gate puts on ``g`` what ``actor_verification`` reads) is
# held by v2's Bindings apply, `tests/test_template_bindings_v2.py`
# (`test_it_commits_as_the_person_and_the_device_renders_through_the_new_one`), since today's
# /templates/bindings, its vehicle here, left at 7.8 (2026-10-15).


class TestAnApprovalCommitsItsApprover:
    """C81, then C105. Approving a drift item ("Update Golden Config")
    committed the device's golden as `Actor: ai-agent`, `Source: ai` (C81),
    then as the approving person with no preview (a second capture path in
    the queue). It then handed off to the capture operation; since the AI
    family's removal (D15) there is no approve route, and the capture is how
    an item closes: it records the device as the verified person and closes
    the item. Through the real routes, read back from git."""

    def test_the_capture_records_the_person_and_closes_the_item(self, tmp_path,
                                                                     monkeypatch):
        import app as app_module
        import routes.golden as golden
        from modules import approval_queue
        from modules.nsot.repo import GoldenItem, save_golden
        from tests.conftest import TEST_PERSON

        monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: str(tmp_path / name))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "t")
        (tmp_path / "t").mkdir()
        ip = "203.0.113.12"
        # The device exists (an approval never mints an identity).
        assert save_golden("t", [GoldenItem("r2", "hostname r2\n", ip, platform="cisco_ios")],
                           source="onboarding", actor="x", allow_new=True)["ok"]
        repo = str(tmp_path / "t" / "config_repo")
        head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout
        running = "hostname r2\ninterface Gi2\n load-interval 30\nend\n"
        device = {"hostname": "r2", "ip": ip, "device_type": "cisco_xe",
                  "platform": "cisco_iosxe"}
        monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [dict(device)])
        monkeypatch.setattr(golden, "_read_running", lambda d, phases=None: (running, ""))
        entry = approval_queue.add_approval(
            "update_golden_config", "drift on r2", ip, "r2", "", {}, "test", list_name="t")
        entry_id = entry["id"] if isinstance(entry, dict) else entry
        client = app_module.app.test_client()
        assert approval_queue.get_pending("t")[0]["id"] == entry_id

        pv = run_capture_preview(client, {"devices": ["r2"]}).get_json()
        assert subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout == head, \
            "the preview committed something"
        h = pv["preview"]["what"]["targets"][0]["select_data"]["hash"]
        out = capture_core.post_apply({
            "confirmations": {"r2": h}, "approvals": {"r2": [entry_id]}}).get_json()
        assert out["approvals"] == {"closed": [entry_id], "left_pending": []}, out
        msg = _last_message(repo)
        assert f"Actor: {TEST_PERSON}" in msg, msg
        assert "Actor-Verified: access" in msg, msg
        assert "Source: capture" in msg, msg
        assert "ai-agent" not in msg, msg
        assert not [e for e in approval_queue.get_pending("t") if e["id"] == entry_id]
