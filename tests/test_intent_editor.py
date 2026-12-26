"""Editing committed intent, from the interface.

Stage 3.1 measured that `/templatize` appeared **zero times** in the rendered
page. Twelve routes — extract, commit, read, **edit**, revert — reachable by
`curl` and nothing else, while "Deploy plan" *read* committed intent and had
a button. The interface could push a change toward a target it had no way to
set.

**Text, not fields.** A structured editor round-trips the document through
the model, so anything the field set does not cover — the `unmodeled:` block
above all — vanishes from the file without appearing in any diff. That is the
exact failure `unmodeled` was built to prevent. Text also means the bytes
reviewed in the diff are the bytes committed.

Honest is not usable on its own, which is what the other two requirements are
for: a line and column on every refusal, and the render diff before the
commit.

Today's editor and its routes (/templatize/committed/<host>, its preview and its save) left at
7.8 on 2026-10-17 (P7-23). These properties are the editor's CORE's
(`modules/nsot/intent_edit.py`), which the v2 device page's Intent tab runs
(`routes/intent_v2.py`; its routes and card in tests/test_intent_editor_v2.py), so the tests
call the core directly, as the tab does, with the status it answers.
"""

import json
import os

import pytest

from tests.js_source import read_shipped

CONFIG = """hostname s4
!
interface GigabitEthernet0/1
 description uplink
 no switchport
!
end
"""


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A repo with one device, committed intent, and a golden capture."""
    from modules.nsot import hostvars, repo as _repo

    list_dir = tmp_path / "lab"
    repo_dir = str(list_dir / "config_repo")
    os.makedirs(os.path.join(repo_dir, "golden"), exist_ok=True)

    # PATCH FIRST. `save_golden()` resolves its own path through
    # `get_list_data_dir()`, so calling it before the patch writes into the
    # REAL data directory -- which is how the first version of this fixture
    # put an s4.cfg into data/lists/lab/. The list name here is arbitrary;
    # had it been "default" it would have written into the live list.
    monkeypatch.setattr("modules.config.get_list_data_dir",
                        lambda name: str(list_dir))
    monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: {
                            "nsot_git_author_name": "NMAS",
                            "nsot_git_author_email": "n@l"}.get(key, default))
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
    # s4's INVENTORY ROW, with its platform (C452): the editor renders through
    # the device's platform and refuses one it does not know, where it once read
    # every unlisted device as cisco_ios.
    import csv as _csv
    from modules.device import DEVICE_CSV_FIELDS
    inventory = list_dir / "devices.csv"
    with open(inventory, "w", newline="", encoding="utf-8") as fh:
        writer = _csv.DictWriter(fh, fieldnames=DEVICE_CSV_FIELDS)
        writer.writeheader()
        for name, ip in (("s4", "192.0.2.14"), ("s9", "192.0.2.9")):
            writer.writerow({"hostname": name, "device_type": "cisco_ios", "ip": ip,
                             "platform": "cisco_ios", "role": "switch"})
    monkeypatch.setattr("modules.device.get_current_device_list",
                        lambda: ("lab", str(inventory)))

    _repo.init_repo(repo_dir)
    # COMMITTED, not merely written. `_captured_golden()` reads at HEAD --
    # the Stage 1.4 fix that stopped the preview serving the legacy store --
    # so a golden in the working tree is invisible to it. Writing the file
    # and skipping the commit made every render return "no captured config",
    # which is the route being right and the fixture being wrong.
    _repo.save_golden("lab", [_repo.GoldenItem("s4", CONFIG, "10.0.0.14")],
                      source="test", actor="test", allow_new=True)
    # Built by the PARSER, not by hand. `_apply_schema_defaults()` fills in
    # keys the templates require -- `services` among them -- so a
    # hand-written document renders with
    # `UndefinedError: 'dict object' has no attribute 'services'`. That was
    # the route reporting a real schema gap correctly and the fixture being
    # an unrealistic document.
    from modules.nsot.parsers import get_parser

    document = get_parser("cisco_ios").parse(CONFIG)
    document["hostname"] = "s4"
    document["unmodeled"] = [{"line": "some-construct nobody modelled",
                              "children": [], "lineno": 12}]
    # COMMITTED, NOT MERELY WRITTEN -- the same correction the golden above
    # needed, arriving for host_vars. `vs_intent` and `document_changed` now
    # read the blob at HEAD rather than the working file, because the working
    # file IS the edit when a person edits on disk, and comparing it to itself
    # is empty by construction. So a fixture that writes intent and skips the
    # commit is testing a device with NO committed intent -- which is now a
    # named third state and a different assertion.
    hostvars.write_committed(repo_dir, document)
    _repo.save_host_vars("lab", ["s4"], actor="test",
                         message="host_vars: s4 seed for the editor tests", source="test")

    import app as nmas

    return {"client": nmas.app.test_client(), "repo": repo_dir,
            "hostvars": hostvars}


class _Answer:
    """The core's answer as the tab reads it: its ``status`` and the rest."""

    def __init__(self, result: dict):
        self.status_code = result.get("status", 200)
        self._body = {k: v for k, v in result.items() if k not in ("status", "parsed")}

    def get_json(self):
        return self._body


def _base(world):
    """The version the editor opened, as Edit hands it out (CONCURRENCY_AUDIT R2)."""
    from modules.nsot import intent_edit
    return intent_edit.open_doc("lab", "s4")["base"]


def _preview(world, text, host="s4"):
    """The check the Intent tab runs as the document is typed (`intent_v2.check`)."""
    from modules.nsot import intent_edit
    return _Answer(intent_edit.preview("lab", host, text))


def _commit(world, text, summary, base=None):
    """The Intent tab's Commit (`intent_v2.commit`), bound to the version opened."""
    from modules.nsot import intent_edit
    return _Answer(intent_edit.commit("lab", "s4", text, summary,
                                      _base(world) if base is None else base, "test"))


class TestValidationRefusesWithLineAndColumn:
    """As the template editor does for Jinja."""

    def test_broken_yaml_gives_a_line(self, world):
        out = _preview(world, "hostname: s4\ninterfaces: [\n  bad\n")
        assert out.status_code == 400
        body = out.get_json()
        assert body["stage"] == "yaml"
        assert isinstance(body["line"], int) and body["line"] >= 1

    def test_broken_yaml_gives_a_column(self, world):
        out = _preview(world, "hostname: s4\n  bad: indent\n")
        body = out.get_json()
        assert body["stage"] == "yaml"
        assert body["column"] is not None

    def test_a_non_mapping_is_refused(self, world):
        body = _preview(world, "- just\n- a\n- list\n").get_json()
        assert body["stage"] == "schema"
        assert "mapping" in body["error"]

    def test_a_document_naming_another_device_is_refused(self, world):
        """How one device's intent lands in another's file."""
        body = _preview(world, "hostname: s1\ninterfaces: []\n").get_json()
        assert body["stage"] == "schema"
        assert "names its own device" in body["error"]

    def test_that_refusal_points_at_the_hostname_line(self, world):
        body = _preview(world, "interfaces: []\nhostname: s1\n").get_json()
        assert body["line"] == 2

    def test_a_valid_document_passes(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        out = _preview(world, text)
        assert out.status_code == 200
        assert out.get_json()["valid"] is True


#: The interface r4's Gi5 became in Lab 8 step 4 (2026-10-20), before its stale keys were
#: removed: an address and `no_shutdown` added beside the `no_ip_address` and `shutdown` it held.
GI5 = ("hostname: s4\ninterfaces:\n- name: GigabitEthernet0/0\n  description: kept\n"
       "- name: GigabitEthernet5\n  ipv4: 192.0.2.1 255.255.255.252\n  no_ip_address: true\n"
       "  shutdown: true\n  no_shutdown: true\n")


class TestContradictoryKeysAreRefusedByName:
    """C1429: an interface holding two keys that undo each other passed every check, both lines
    rendered, and the device kept the template's later one. The check refuses each pair by
    name, both keys and the interface, at the preview and the commit alike (one `validate`)."""

    def test_both_of_step_4s_pairs_are_named(self, world):
        body = _preview(world, GI5).get_json()
        assert body["stage"] == "schema"
        err = body["error"]
        assert "GigabitEthernet5 sets both 'shutdown' and 'no_shutdown'" in err
        assert "GigabitEthernet5 sets both 'ipv4' and 'no_ip_address'" in err
        assert "ends up with no address" in err

    def test_the_refusal_points_at_the_interface(self, world):
        body = _preview(world, GI5).get_json()
        assert body["line"] == 5, body

    def test_no_switchport_with_a_switchport_key(self, world):
        text = ("hostname: s4\ninterfaces:\n- name: GigabitEthernet0/1\n  no_switchport: true\n"
                "  switchport_mode: access\n")
        assert ("GigabitEthernet0/1 sets both 'switchport_mode' and 'no_switchport'"
                in _preview(world, text).get_json()["error"])

    def test_the_commit_refuses_it_too(self, world):
        out = _commit(world, GI5, "C1429: a contradiction")
        assert out.status_code == 400
        assert "sets both" in out.get_json()["error"]

    @pytest.mark.parametrize("keep", ["shutdown", "no_shutdown"])
    def test_one_of_each_pair_passes(self, world, keep):
        """The controls: an address alone, and either admin key alone, are fine; an empty value
        (false) is no value."""
        text = GI5.replace("  no_ip_address: true\n", "  no_ip_address: false\n")
        text = text.replace("  shutdown: true\n" if keep == "no_shutdown" else
                            "  no_shutdown: true\n", "")
        body = _preview(world, text).get_json()
        assert "sets both" not in body.get("error", ""), body


class TestUnshuttingNeedsNoShutdown:
    """R5 (2026-10-30): an interface intent shut, edited to `shutdown: false` alone, renders
    neither line, and a merge-only deploy leaves the port shut, the plan offering nothing to
    bring it up. The editor refuses that edit by name and says the one admin state that works."""

    def test_the_check_names_the_interface_and_the_key_to_set(self):
        from modules.nsot import hostvars
        committed = {"interfaces": [{"name": "GigabitEthernet5", "shutdown": True}]}
        edited = {"interfaces": [{"name": "GigabitEthernet5", "shutdown": False,
                                  "no_shutdown": False}]}
        (got,) = hostvars.unshut_problems(committed, edited)
        assert got[0] == 0 and "GigabitEthernet5 goes from shutdown: true to shutdown: false" \
            in got[1] and "set no_shutdown: true as well" in got[1]

    @pytest.mark.parametrize("edited,committed", [
        ({"shutdown": False, "no_shutdown": True}, {"shutdown": True}),     # brought up rightly
        ({"shutdown": False, "no_shutdown": False}, {"shutdown": False}),   # never shut
        ({"shutdown": True, "no_shutdown": False}, {"shutdown": True}),     # still shut
    ], ids=["no_shutdown-set", "never-shut", "still-shut"])
    def test_the_controls_pass(self, edited, committed):
        from modules.nsot import hostvars
        assert hostvars.unshut_problems({"interfaces": [dict(name="Gi5", **committed)]},
                                        {"interfaces": [dict(name="Gi5", **edited)]}) == []

    def test_preview_and_commit_refuse_it_against_what_is_committed(self, world):
        """s4's own committed intent with its first interface shut and committed, then edited
        back to `shutdown: false` alone."""
        import yaml

        from modules.nsot import intent_edit
        doc = yaml.safe_load(intent_edit.open_doc("lab", "s4")["yaml"])
        iface = doc["interfaces"][0]
        iface.update(shutdown=True, no_shutdown=False)
        first = _commit(world, yaml.safe_dump(doc, sort_keys=False), "R5: out of service")
        assert first.status_code == 200 and first.get_json()["ok"], first.get_json()
        iface.update(shutdown=False)
        trap = yaml.safe_dump(doc, sort_keys=False)
        body = _preview(world, trap).get_json()
        assert body["stage"] == "schema", body
        assert f"{iface['name']} goes from shutdown: true to shutdown: false" in body["error"]
        assert _commit(world, trap, "R5: back up").status_code == 400
        iface.update(no_shutdown=True)
        up = _preview(world, yaml.safe_dump(doc, sort_keys=False)).get_json()
        assert "goes from shutdown: true" not in up.get("error", ""), up


class TestTheSecretGuardsApplyInTheEDITOR:
    """`write_committed_text()` refuses at commit; the editor must refuse
    before the operator has typed a summary and pressed the button."""

    def test_a_resolved_secret_is_refused_at_preview(self, world, monkeypatch):
        monkeypatch.setattr(
            "modules.nsot.hostvars.assert_no_secret_values",
            lambda text, host: (_ for _ in ()).throw(
                Exception("a resolved secret value appears in host_vars")))
        body = _preview(world, "hostname: s4\ninterfaces: []\n").get_json()
        assert body["stage"] == "secrets"
        assert "resolved secret" in body["error"]

    def test_non_printable_content_is_refused(self, world):
        body = _preview(world, "hostname: s4\ndescription: a—b\n").get_json()
        assert body["ok"] is False


class TestAnAccountChangeIsRefusedAtPreview:
    """C3510: the Intent tab's preview said an edit was deployable where the deploy plan then
    refused it, `CredentialWouldChange`: an account the device holds, rendered another way. The
    preview asks the deploy's own preparation (`intent_edit.deploy_verdict`), so the two agree,
    and the refusal names the account's form, never its value."""

    HASH = "$1$aB3x$NotARealHashNotReal0"

    def _edit(self, world, tmp_path, monkeypatch, privilege):
        from modules import credentials as C
        from modules.nsot import hostvars, repo as _repo
        from modules.nsot.parsers import get_parser

        monkeypatch.setattr(C, "_FILE", str(tmp_path / "credential_profiles.json"))
        monkeypatch.setattr("modules.nsot.approval.is_approved",
                            lambda repo, template, host_vars=None: True)
        held = CONFIG.replace("hostname s4\n", "hostname s4\nusername admin privilege 15 "
                              f"secret 5 {self.HASH}\n")
        _repo.save_golden("lab", [_repo.GoldenItem("s4", held, "192.0.2.14")],
                          source="test", actor="test")
        doc = get_parser("cisco_ios").parse(held)
        for ref, value in (doc.get("secrets") or {}).items():
            C.set_template_secret(C.template_secret_key("lab", "s4", ref), value,
                                  list_name="lab")
        doc = hostvars.from_yaml(hostvars.to_yaml(doc))
        doc["hostname"] = "s4"
        (user,) = [u for u in doc["users"] if u.get("name") == "admin"]
        user["privilege"] = privilege
        return _preview(world, hostvars.to_yaml(doc)).get_json()

    def test_an_account_rendered_otherwise_is_not_deployable_and_says_why(
            self, world, tmp_path, monkeypatch):
        body = self._edit(world, tmp_path, monkeypatch, 1)
        assert body["ok"] is True and body["deployable"] is False, body
        (why,) = [r for r in body["blocking_reasons"] if "credential" in r]
        assert "would rewrite 1 credential(s) the device already holds" in why
        assert "username:admin" in why
        assert self.HASH not in json.dumps(body)

    def test_the_account_as_the_device_holds_it_is_not_refused(
            self, world, tmp_path, monkeypatch):
        body = self._edit(world, tmp_path, monkeypatch, 15)
        assert body["ok"] is True, body
        assert not [r for r in body["blocking_reasons"] if "credential" in r], body


class TestTheRenderDiffIsShownBeforeCommitting:
    def test_an_edit_reports_what_it_changes(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text.replace("uplink", "uplink to core")).get_json()
        assert body["ok"] is True
        assert body["vs_intent_changed"] is True
        assert "uplink to core" in body["vs_intent"]

    def test_an_unchanged_document_reports_no_change(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text).get_json()
        assert body["vs_intent_changed"] is False

    def test_it_also_reports_what_a_deploy_would_push(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text.replace("uplink", "uplink to core")).get_json()
        assert "vs_device" in body

    def test_nothing_is_written_by_a_preview(self, world):
        before = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        _preview(world, before.replace("uplink", "CHANGED"))
        after = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        assert after == before


class TestAnEditIsRecordedAsOne:
    """C365: a person's edit of committed intent was committed `Source: extraction`, so
    History drew a hand edit as "Intent committed (extraction)" and the device list as "an
    extraction"."""

    def test_the_commit_names_an_intent_edit_and_is_drawn_as_one(self, world):
        import subprocess

        from modules.device_list import SOURCE_WORDS

        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        assert _commit(world, text.replace("uplink", "uplink to core"), "retitle").get_json()["ok"]
        source = subprocess.run(["git", "-C", world["repo"], "log", "-1",
                                 "--format=%(trailers:key=Source,valueonly)"],
                                capture_output=True, text=True, check=True).stdout.strip()
        assert source == "intent-edit", source
        assert SOURCE_WORDS[source] == "an intent edit"

    def test_c895_history_draws_the_edit_as_one_with_its_stated_reason(self, world):
        """C895: History's row for a person's edit says "Intent committed (intent-edit)", and
        its detail is the commit's subject, which holds the reason the person typed."""
        from modules import history_sources as HS

        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        out = _commit(world, text.replace("uplink", "uplink to core"), "retitle for c895")
        assert out.get_json()["ok"]
        from modules.nsot import listref
        got = HS.timeline(listref.resolve("lab"), device="s4", kinds=["intent"])
        (row,) = [e for e in got["events"] if "retitle for c895" in (e.get("detail") or "")]
        assert row["what"] == "Intent committed (intent-edit)", row


class TestTextPreservesWhatAModelWouldDrop:
    """The decisive reason for text over fields."""

    def test_the_unmodeled_block_survives_a_round_trip(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        assert "unmodeled" in text
        edited = text.replace("uplink", "uplink to core")
        _commit(world, edited, "retitle uplink")
        after = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        assert "some-construct nobody modelled" in after, (
            "the unmodeled block vanished -- the failure it was built to "
            "prevent")

    def test_the_committed_bytes_are_the_reviewed_bytes(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        edited = text.replace("uplink", "uplink to core")
        _commit(world, edited, "retitle")
        after = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        assert after == edited, "the text was translated on the way through"


class TestTheLoopCloses:
    """Edit intent -> see the plan -> deploy. The acceptance item: after
    committing, the plan shows exactly that change and nothing else."""

    def test_a_commit_creates_one_commit_with_the_summary(self, world):
        import subprocess

        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        out = _commit(world, text.replace("uplink", "uplink to core"), "retitle the uplink")
        assert out.get_json()["ok"] is True
        subject = subprocess.run(
            ["git", "-C", world["repo"], "log", "-1", "--format=%s"],
            capture_output=True, text=True).stdout.strip()
        assert subject == "host_vars: s4 retitle the uplink"

    def test_a_summary_is_required(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        out = _commit(world, text, "  ")
        assert out.status_code == 400
        assert "says nothing in a log" in out.get_json()["error"]

    def test_the_committed_edit_is_what_the_next_render_uses(self, world):
        """The loop's closing condition, checked on the artifact the deploy
        plan builds from rather than on the plan route, which needs an
        inventory this fixture does not have."""
        from modules.nsot import hostvars

        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        _commit(world, text.replace("uplink", "uplink to core"), "retitle")
        committed = hostvars.read_committed(world["repo"], "s4")
        descriptions = [i.get("description") for i in committed["interfaces"]]
        assert descriptions == ["uplink to core"]


# Its entry point, today's device row's Edit intent and the modal's Commit armed by a passing
# check, left with today's editor at 7.8 (2026-10-17, P7-23): the Intent tab's Edit, checked as
# typed, its commit refused while the document is invalid (tests/test_intent_editor_v2.py).


class TestApprovalIsConsultedNotAssumed:
    """The blocker on the first real run of the loop.

    The editor reported *"template 'cisco_ios/base.j2' is not approved for
    this device"* on a device whose template had been approved the day
    before. It read as an approval that had revoked itself overnight -- the
    precise failure the scheme-2 correction was made to stop.

    It was not. `build_artifact()` takes `template_approved` as a plain
    argument defaulting to **False**, and
    `render_artifact.py` turns a False into that sentence. This route built
    artifacts directly and never called `approval.is_approved()`, so the
    message was produced **without consulting the approval store at all**.

    A caller that forgets the check does not get a missing feature. It gets a
    confident, wrong statement about something it never looked at.
    """

    def test_the_editor_does_not_build_artifacts_directly(self):
        from tests.astcheck import calls_in

        from modules.nsot import intent_edit
        from routes import intent_v2

        for fn in (intent_edit.preview, intent_v2.check):
            assert calls_in(fn, "build_artifact") == 0, (
                "building directly defaults template_approved to False, which is "
                "reported as 'not approved' without asking")

    def test_it_uses_the_helper_that_resolves_approval(self):
        from tests.astcheck import calls_in

        from modules.nsot import intent_edit

        assert calls_in(intent_edit.preview, "artifact_for") >= 1

    def test_an_approved_template_is_not_reported_unapproved(self, world,
                                                              monkeypatch):
        """Behavioural, not only structural.

        Asserts the SPECIFIC reason is absent rather than that `deployable`
        is True: this fixture carries an unacknowledged `unmodeled` line, so
        it is legitimately not deployable for an unrelated reason. Keying on
        the summary flag would make the test depend on the fixture having no
        other blockers, which is a different claim than the one under test.
        """
        monkeypatch.setattr("modules.nsot.approval.is_approved",
                            lambda repo, template, host_vars=None: True)
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text).get_json()
        assert not any("not approved" in r for r in body["blocking_reasons"]), \
            body["blocking_reasons"]

    def test_an_unapproved_template_still_blocks(self, world, monkeypatch):
        """The gate must still gate."""
        monkeypatch.setattr("modules.nsot.approval.is_approved",
                            lambda repo, template, host_vars=None: False)
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text).get_json()
        assert body["deployable"] is False
        assert any("not approved" in r for r in body["blocking_reasons"])

    def test_the_helper_is_shared_with_bulk_intent(self):
        """Two renders asking the same question must ask it the same way; the
        divergence is what produced this. (Today's template preview, which shared it,
        left at 7.8, P7-23; bulk intent's render shares it now.)"""
        from tests.astcheck import calls_in

        from routes import templatize

        assert calls_in(templatize._bulk_render_and_eligible, "artifact_for") >= 1



class TestApprovalIsNotKeyedOnThisDevicesIntent:
    """The correction to the correction.

    The first fix resolved approval by building the artifact, reading its
    parsed `host_vars`, and passing `{hostname: host_vars}` to
    `is_approved()` -- then building a second time. The docstring said the
    order was *forced*, "because `is_approved()` is keyed on the device's
    parsed host_vars".

    It is not, and saying so reinstates in prose the coupling scheme 2 exists
    to remove. `binding_fingerprint()` accepts `host_vars_by_device` and
    ignores it deliberately: under scheme 1 a successful deploy changed the
    device's capture, moved the hash, and revoked the approval **that had
    authorised it**. A comment asserting a dependency the code does not have
    is how that gets reintroduced by someone who believed the comment.

    So the verdict must not vary with this device's intent, and the helper
    must not pretend otherwise by passing a one-device stand-in for the bound
    set it does not have.
    """

    def test_the_verdict_does_not_vary_with_this_devices_intent(self, world,
                                                                monkeypatch):
        """Behavioural. Two very different documents, one verdict."""
        from modules.nsot.template_inputs import artifact_for

        seen = []
        monkeypatch.setattr("modules.nsot.approval.is_approved",
                            lambda *a, **kw: seen.append((a, kw)) or True)

        base = world["hostvars"].read_committed(world["repo"], "s4")
        other = dict(base, hostname="s4",
                     unmodeled=[{"line": "totally different", "children": [],
                                 "lineno": 1}])
        for host_vars in (base, other):
            artifact_for("s4", CONFIG, world["repo"], "cisco_ios",
                         "cisco_ios/base.j2", host_vars=host_vars)

        assert len(seen) == 2
        assert seen[0] == seen[1], (
            "the approval question changed because this device's intent did; "
            "that is scheme 1")

    def test_no_stand_in_for_the_bound_set_is_passed(self, world, monkeypatch):
        """A wrong value survives precisely because nothing reads it."""
        from modules.nsot.template_inputs import artifact_for

        seen = []
        monkeypatch.setattr("modules.nsot.approval.is_approved",
                            lambda *a, **kw: seen.append((a, kw)) or True)
        artifact_for("s4", CONFIG, world["repo"], "cisco_ios",
                     "cisco_ios/base.j2")

        args, kwargs = seen[0]
        passed = list(args[2:]) + list(kwargs.values())
        assert all(v is None for v in passed), (
            "the bound set is read from the repo; this caller does not have "
            "it and must not invent one: %r" % (passed,))

    def test_the_artifact_is_built_once(self):
        """The second build existed only to serve the false coupling."""
        from tests.astcheck import calls_in

        from modules.nsot import template_inputs as templates

        assert calls_in(templates.artifact_for, "build_artifact") == 1

class TestTheUnchangedDocumentSaysSo:
    """Opening the editor and pressing Check without typing reported "the
    document differs from what is committed" -- a claim about the document,
    made whenever the RENDER was unchanged."""

    def test_an_untouched_document_reports_no_change(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text).get_json()
        assert body["document_changed"] is False
        assert body["vs_intent_changed"] is False

    def test_a_changed_document_says_so(self, world):
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text.replace("uplink", "uplink to core")).get_json()
        assert body["document_changed"] is True

    def test_a_comment_only_change_is_document_changed_but_not_render_changed(
            self, world):
        """The state the old message described, which does exist -- it was
        just not the one being shown."""
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text + "\n# a trailing comment\n").get_json()
        assert body["document_changed"] is True
        assert body["vs_intent_changed"] is False

    def test_the_comparison_is_byte_for_byte(self, world):
        """Whitespace counts. The text-over-fields decision rests on the
        bytes surviving the round trip, so the check has to be on bytes."""
        text = open(os.path.join(world["repo"], "host_vars", "s4.yml")).read()
        body = _preview(world, text + "\n").get_json()
        assert body["document_changed"] is True

    def test_the_ui_has_three_branches(self):
        """The Intent tab's check (today's modal left at 7.8, P7-23): the edit's changes; the
        document changed and its render did not; nothing changed at all."""
        path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "templates", "v2", "_intent_check.html")
        source = read_shipped(path)
        assert "d.edit_changes" in source
        assert "p.document_changed" in source and "its render did not" in source
        assert "the document is what is committed" in source


# Today's modal re-measured CodeMirror when it was shown; the modal and the vendored
# CodeMirror left with today's editor at 7.8 (2026-10-17, P7-23). The Intent tab edits in a
# plain text area, in place.


class TestVsIntentReadsGitNotTheWorkingTree:
    """*"What is committed"* has to mean **committed**.

    `read_committed()` opens the file on disk — correct for *"what would
    deploy"*, wrong for *"what does my edit change"*. Editing the file
    directly, which is how a person actually works, made `vs_intent` compare
    the edit against itself: **empty by construction, permanently**.

    The worse half: `document_changed` was added precisely to disambiguate an
    empty `vs_intent` — its comment said so — and it read the **same working
    file**, so the disambiguator was fooled by the cause it existed to expose.
    Two signals that look independent, sharing one source, so their agreement
    carried no information.
    """

    def test_an_on_disk_edit_still_produces_a_diff(self, world):
        """The case that was vacuous: the file is edited in place, so the
        working tree and the posted text are identical."""
        from modules.nsot import hostvars

        document = hostvars.read_committed(world["repo"], "s4")
        document["ntp_servers"] = list(document.get("ntp_servers") or []) + \
            ["203.0.113.99"]
        edited = hostvars.to_yaml(document)
        # Edit the file in place, exactly as an operator with an editor does.
        with open(hostvars.committed_path(world["repo"], "s4"), "w",
                  encoding="utf-8") as handle:
            handle.write(edited)

        body = _preview(world, edited).get_json()
        assert body["ok"] is True
        assert body["document_changed"] is True, \
            "document_changed compared the edit against itself"
        assert body["vs_intent_changed"] is True, \
            "vs_intent compared the edit against itself"
        assert "203.0.113.99" in body["vs_intent"]

    def test_the_committed_blob_is_read_through_a_scoped_source(self):
        """Bounded at the call site, not by the function being careful."""
        import inspect

        from modules.nsot import hostvars

        source = inspect.getsource(hostvars.committed_at_head)
        assert "RefSource" in source
        assert 'allow=("host_vars/",)' in source

    def test_reading_out_of_scope_is_refused(self, world):
        from modules.nsot.repo import RefSource, ScopeRefused

        source = RefSource(world["repo"], "HEAD", allow=("host_vars/",))
        with pytest.raises(ScopeRefused):
            source.read("templates/cisco_ios/base.j2")


class TestNeverCommittedIsItsOwnState:
    """**"No committed intent" and "committed and unchanged" both rendered as
    an empty diff**, and the operator could not tell them apart — the
    absent-versus-empty distinction that erased the settings file, arriving in
    the editor.

    And the same absence means opposite things: mid-onboarding it is normal;
    for a device that has been in the fleet for weeks it is a gap.
    """

    def _uncommitted(self, world):
        """A device whose intent exists on disk and in no commit."""
        from modules.nsot import hostvars
        from modules.nsot.parsers import get_parser

        from modules.nsot import repo as _repo

        # A capture too: the preview refuses before it reaches the intent
        # state without one, so a fixture lacking it tests the wrong refusal.
        _repo.save_golden("lab", [_repo.GoldenItem("s9", CONFIG, "10.0.0.9")],
                          source="test", actor="test", allow_new=True)
        document = get_parser("cisco_ios").parse(CONFIG)
        document["hostname"] = "s9"
        hostvars.write_committed(world["repo"], document)
        return hostvars.to_yaml(document)

    def test_the_state_is_reported(self, world):
        from modules.nsot import hostvars

        text = self._uncommitted(world)
        body = _preview(world, text, host="s9").get_json()
        assert body["intent_state"] == hostvars.NEVER_COMMITTED

    def test_the_committed_device_is_NOT_in_that_state(self, world):
        """**The floor.** A route answering `never_committed` for everything
        would satisfy the test above and make the state meaningless."""
        from modules.nsot import hostvars

        document = hostvars.read_committed(world["repo"], "s4")
        body = _preview(world, hostvars.to_yaml(document)).get_json()
        assert body["intent_state"] == hostvars.COMMITTED
        assert body["intent_note"] is None

    def test_it_carries_a_note_a_reader_can_act_on(self, world):
        text = self._uncommitted(world)
        body = _preview(world, text, host="s9").get_json()
        note = body["intent_note"]
        assert note and "no committed intent" in note["note"].lower()
        assert "Extract" in note["note"], \
            "the note must name the action, not only the absence"

    def test_mid_onboarding_is_normal_and_says_so(self, world):
        """The same absence, the opposite meaning."""
        from modules.nsot import hostvars, manifest as _m
        from modules.nsot.repo import adopt_identity

        identity = adopt_identity(hostname="s9", mgmt_ip="10.0.0.9")
        _m.upsert_device(world["repo"], identity, "s9", mgmt_ip="10.0.0.9",
                         platform="cisco_ios", pending=True)
        # `pending` is DERIVED from onboarded_at/verified_at; the manifest
        # stores no such key. Asserted here so the helper cannot go back to
        # reading a field nothing writes.
        entry = _m.find_by_name(world["repo"], "s9")[1]
        assert entry.get("onboarded_at") and not entry.get("verified_at")
        note = hostvars.intent_gap_note(world["repo"], "s9")
        assert note["pending"] is True
        assert note["severity"] == "info"
        assert "normal" in note["note"]

    def test_a_settled_device_is_flagged_as_a_gap(self, world):
        from modules.nsot import hostvars

        note = hostvars.intent_gap_note(world["repo"], "s4")
        assert note["pending"] is False
        assert note["severity"] == "warning"
        assert "cannot be deployed" in note["note"]

    def test_one_producer_for_the_on_disk_name(self):
        """The git reader and the working-tree reader must spell the file the
        same way, or they disagree about which file they are discussing."""
        import inspect

        from modules.nsot import hostvars

        assert "_safe_hostname" in inspect.getsource(hostvars.committed_path)
        assert "_safe_hostname" in inspect.getsource(hostvars.committed_at_head)


class TestNoBackupStore:
    """C683: the intent editor and bulk intent render against the device's committed golden
    only. The backup store they fell back to retires at 7.8; a device with a backup and no
    golden is told it has no golden, and nothing reads the store. C632 (2026-10-14): today's
    template preview, the last reader, the same; Backups left, and the backup planted here is
    a file an install may still hold."""

    def _backup_only(self, world):
        import yaml
        from modules.nsot.parsers import get_parser
        backups = os.path.join(os.path.dirname(world["repo"]), "backups")
        os.makedirs(backups, exist_ok=True)
        with open(os.path.join(backups, "s9_20261011.cfg"), "w", encoding="utf-8") as fh:
            fh.write(CONFIG.replace("hostname s4", "hostname s9"))
        doc = get_parser("cisco_ios").parse(CONFIG.replace("hostname s4", "hostname s9"))
        doc["hostname"] = "s9"
        doc.pop("secrets", None)      # committed intent holds secret names only, never a map
        return yaml.safe_dump(doc)

    def test_the_editor_says_no_golden_for_a_device_with_only_a_backup(self, world):
        from modules.nsot import intent_edit
        got = intent_edit.preview("lab", "s9", self._backup_only(world))
        assert got["ok"] and got["rendered"] == "", got
        assert "No saved config is recorded for this device yet" in got["message"]

    def test_bulk_intent_refuses_a_device_with_only_a_backup(self, world):
        import routes.templatize as T
        self._backup_only(world)
        render, _eligible = T._bulk_render_and_eligible("lab", world["repo"])
        with pytest.raises(RuntimeError, match="no saved config is recorded for it yet"):
            render("s9", {"hostname": "s9"})

    def test_todays_template_preview_is_gone(self, world):
        """C632: it rendered from the newest file in `backups/` when a device had no golden,
        then from the golden alone; it left with today's template editor at 7.8 (2026-10-17,
        P7-23), and `_captured_golden`, the read it rendered from, reads the golden alone."""
        import inspect

        from modules.nsot import template_inputs as templates

        self._backup_only(world)
        assert world["client"].get("/templates/preview/s9").status_code == 404
        assert templates._captured_golden("s9", "lab") == (None, "")
        assert "backups" not in inspect.getsource(templates._captured_golden).split('"""')[-1]

    def test_todays_refresh_capture_is_gone(self, world):
        """C632: it delegated to today's backup route, which left with Backups at 7.8."""
        assert world["client"].post("/templates/refresh-capture/s4").status_code == 404
