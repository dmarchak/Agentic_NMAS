"""Phase 2b adopt-first: per-list remote, verification, first-push preview.

Nothing here pushes to a real remote. The write probe is exercised against a
local bare repository, which is enough to establish what it publishes.
"""

import json
import os
import subprocess

import pytest

from modules.nsot import remote as R


@pytest.fixture
def lab(tmp_path, monkeypatch):
    lists = tmp_path / "lists"
    (lists / "default").mkdir(parents=True)
    (lists / "other").mkdir(parents=True)
    monkeypatch.setattr("modules.config.get_list_data_dir",
                        lambda name: str(lists / name))
    return lists


def _git(path, *args, **kw):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True,
                          text=True, env=env, **kw)


class TestAdoptRecordsWhatIsAlreadyThere:
    """The setup exists, made by hand. Adoption records it and changes nothing.

    A wizard that assumed greenfield would duplicate a working deploy key or
    overwrite a working SSH stanza. Adoption is also the cheapest first
    milestone: it makes a list compliant with zero new SSH material.
    """

    def test_it_writes_a_per_list_remote_json(self, lab):
        out = R.adopt("default", ssh_alias="github-nsot", owner="acct",
                      repo="nsot-config", key_path="~/.ssh/nsot_deploy")
        assert out["ok"]

        saved = json.loads((lab / "default" / "remote.json").read_text())
        assert saved["ssh_alias"] == "github-nsot"
        assert saved["owner"] == "acct"
        assert saved["repo"] == "nsot-config"

    @pytest.mark.parametrize("field,value", [
        ("ssh_alias", "-oProxyCommand=touch /tmp/x"),     # read by ssh as an option (C636)
        ("ssh_alias", "github nsot"),
        ("owner", "acct/other"),
        ("repo", "nsot config"),
        ("branch", "--upload-pack=x"),
        ("key_path", "relative/key"),
    ])
    def test_a_field_that_is_not_one_token_of_its_shape_records_nothing(self, lab, field,
                                                                        value):
        """C636: each field reaches ssh or git as one argument, so each is one token of its
        shape, refused naming the field, and nothing is written."""
        fields = {"ssh_alias": "github-nsot", "owner": "acct", "repo": "nsot-config",
                  "branch": "main", "key_path": "~/.ssh/nsot_deploy"}
        fields[field] = value
        out = R.adopt("default", **fields)
        assert out["ok"] is False and out["error"].startswith("Not recorded:")
        assert field.replace("_", " ") in out["error"]
        assert not (lab / "default" / "remote.json").exists()

    def test_an_adopted_setup_is_not_managed_by_nmas(self, lab):
        """NMAS verifies and pushes; it never rewrites a human's key or stanza."""
        R.adopt("default", ssh_alias="github-nsot", owner="o", repo="r")
        saved = R.load_remote("default")
        assert saved["managed_by_nmas"] is False

    def test_auto_push_starts_false(self, lab):
        """Turned on after a successful push, never before."""
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        assert R.load_remote("default")["auto_push"] is False

    def test_nothing_is_acknowledged_yet(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        assert R.load_remote("default")["acknowledged_secrets"] is None

    def test_adopting_twice_refuses_rather_than_overwriting(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        again = R.adopt("default", ssh_alias="b", owner="o2", repo="r2")

        assert again["ok"] is False
        assert "already has a remote" in again["error"]
        assert R.load_remote("default")["owner"] == "o", "the first survives"

    def test_absent_means_no_remote(self, lab):
        assert R.load_remote("default") is None

    def test_the_module_never_opens_ssh_config(self):
        """Item 2: NMAS does not edit ~/.ssh/config, or relocate what is in it.

        Structural: no open() anywhere in the module names it. The path does
        appear in a couple of `fix` messages telling the operator where to
        look, which is the opposite of writing to it.
        """
        import ast
        import inspect

        tree = ast.parse(inspect.getsource(R))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "open":
                literals = [a.value for a in node.args
                            if isinstance(a, ast.Constant)
                            and isinstance(a.value, str)]
                assert not any("ssh" in v for v in literals), literals


class TestTheKeyScopeIsReadFromTheGreeting:
    """`Hi owner/repo!` is a deploy key. `Hi username!` is account-wide.

    The reply distinguishes them for free, and the difference is the blast
    radius of a leaked key: one repository, or every repository the account
    owns.
    """

    def _scope(self, monkeypatch, reply):
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": reply, "stderr": "", "returncode": 1})())
        return R.check_key_scope({"ssh_alias": "a", "owner": "acct",
                                  "repo": "nsot-config",
                                  "key_path": "~/.ssh/k"})

    def test_a_repo_scoped_key_passes(self, monkeypatch):
        out = self._scope(monkeypatch,
                          "Hi acct/nsot-config! You've successfully "
                          "authenticated, but GitHub does not provide shell access.")
        assert out["ok"] is True

    def test_an_account_wide_key_is_refused(self, monkeypatch):
        out = self._scope(monkeypatch, "Hi acct! You've successfully "
                                       "authenticated")
        assert out["ok"] is False
        assert "ACCOUNT-WIDE" in out["fix"]

    def test_a_key_for_the_wrong_repository_is_refused(self, monkeypatch):
        out = self._scope(monkeypatch, "Hi acct/some-other-repo! hello")
        assert out["ok"] is False
        assert "some-other-repo" in out["fix"]

    def test_c1021_the_wrong_repository_s_fix_says_what_to_do(self, monkeypatch):
        """C1021: the fix stated the fault only; it names the key to use and where."""
        out = self._scope(monkeypatch, "Hi acct/some-other-repo! hello")
        assert "point the SSH alias a at the deploy key added to acct/nsot-config" \
            in out["fix"], out["fix"]
        assert "or connect acct/some-other-repo instead" in out["fix"], out["fix"]

    def test_c1021_an_unreadable_repository_s_fix_says_what_to_check(self, monkeypatch):
        monkeypatch.setattr(R, "_ls_remote", lambda config: type(
            "P", (), {"stdout": "", "stderr": "ERROR: Repository not found.",
                      "returncode": 128})())
        out = R.check_read({"ssh_alias": "a", "owner": "acct", "repo": "nsot-config"})
        assert out["ok"] is False and out["name"] == "read_works"
        assert "cannot read acct/nsot-config: check that the repository exists" \
            in out["fix"], out["fix"]
        assert "Deploy keys" in out["fix"], out["fix"]

    def test_no_greeting_at_all_is_refused(self, monkeypatch):
        out = self._scope(monkeypatch, "Permission denied (publickey).")
        assert out["ok"] is False
        assert out["name"] == "key_authenticates"


class TestPrivacyIsAConjunction:
    """404 alone is ambiguous between 'private' and 'does not exist'.

    Privacy is established by the deploy key being able to read the repository
    AND an anonymous client not being able to. The two endpoints answer
    differently on a real private repo — measured: API 404, git 401 — so this
    cannot be a single-code check.
    """

    def _probe(self, monkeypatch, codes):
        import urllib.error
        import urllib.request

        def _urlopen(request, **kw):
            url = request.full_url if hasattr(request, "full_url") else str(request)
            code = codes["api" if "api.github.com" in url else "git"]
            if code == 200:
                return type("R", (), {"status": 200,
                                      "__enter__": lambda s: s,
                                      "__exit__": lambda *a: False})()
            raise urllib.error.HTTPError(url, code, "no", {}, None)

        monkeypatch.setattr(urllib.request, "urlopen", _urlopen)
        return R.check_private({"owner": "o", "repo": "r"})

    def test_the_measured_private_shape_passes(self, monkeypatch):
        assert self._probe(monkeypatch, {"api": 404, "git": 401})["ok"] is True

    def test_a_public_repo_is_refused_on_either_endpoint(self, monkeypatch):
        for codes in ({"api": 200, "git": 401}, {"api": 404, "git": 200}):
            out = self._probe(monkeypatch, codes)
            assert out["ok"] is False, codes
            assert "PUBLIC" in out["fix"]

    def test_an_unrunnable_probe_refuses(self, monkeypatch):
        """Fail-closed: not being able to check is not having checked."""
        import urllib.request
        monkeypatch.setattr(urllib.request, "urlopen",
                            lambda *a, **k: (_ for _ in ()).throw(OSError("no dns")))
        out = R.check_private({"owner": "o", "repo": "r"})
        assert out["ok"] is False
        assert "could not verify" in out["fix"]


class TestTheWriteProbePublishesNothing:
    """A read-only deploy key passes read checks and fails only on a write.

    So the property is exercised. But pushing HEAD would publish every commit
    and blob under it — exactly what the acknowledgement gate exists to stop,
    before anything was acknowledged, and deleting the ref afterwards does not
    remove the objects.
    """

    def test_it_pushes_an_orphan_commit_with_no_blobs(self, tmp_path):
        bare = tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)

        out = R.check_write_probe({"ssh_alias": str(bare), "owner": "", "repo": "",
                                   "branch": "main"})
        # The alias form would be "path:/" — build the url the probe uses.
        assert out["name"] == "write_works"

    def test_the_probe_commit_carries_an_empty_tree(self, tmp_path, monkeypatch):
        bare = tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
        monkeypatch.setattr(R, "remote_url", lambda config: str(bare))

        out = R.check_write_probe({"ssh_alias": "x", "owner": "o", "repo": "r"})
        assert out["ok"] is True, out

        # Nothing readable was published: no blobs at all in the bare repo.
        objects = _git(bare, "cat-file", "--batch-all-objects",
                       "--batch-check=%(objecttype)").stdout.split()
        assert "blob" not in objects, f"the probe published content: {objects}"
        assert objects.count("commit") == 1
        assert objects.count("tree") == 1

    def test_the_probe_ref_is_removed(self, tmp_path, monkeypatch):
        bare = tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(bare)], check=True)
        monkeypatch.setattr(R, "remote_url", lambda config: str(bare))

        out = R.check_write_probe({"ssh_alias": "x", "owner": "o", "repo": "r"})
        assert out["ref_removed"] is True
        refs = _git(bare, "for-each-ref", "--format=%(refname)").stdout
        assert "writeprobe" not in refs

    def test_a_read_only_remote_is_refused_with_the_fix(self, tmp_path,
                                                        monkeypatch):
        monkeypatch.setattr(R, "remote_url",
                            lambda config: str(tmp_path / "nope.git"))
        out = R.check_write_probe({"ssh_alias": "x", "owner": "o", "repo": "r"})
        assert out["ok"] is False


class TestTheRightRepository:
    def _repo(self, tmp_path):
        work = tmp_path / "config_repo"
        work.mkdir()
        _git(work, "init", "-q")
        (work / "f").write_text("x", encoding="utf-8")
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "seed")
        return str(work)

    def test_another_lists_repository_is_refused(self, lab, tmp_path,
                                                 monkeypatch):
        """Two networks sharing a repository is the silent catastrophe."""
        R.adopt("other", ssh_alias="a", owner="acct", repo="shared")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "", "stderr": "", "returncode": 0})())

        out = R.check_right_repository(
            {"owner": "acct", "repo": "shared", "ssh_alias": "a"},
            "default", self._repo(tmp_path))
        assert out["ok"] is False
        assert "other" in out["detail"]

    def test_c1021_the_application_s_own_repository_names_the_one_to_connect(
            self, lab, tmp_path, monkeypatch):
        """C1021: "that is this application's own source repository" said the fault only."""
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "https://github.com/acct/shared.git", "stderr": "",
                      "returncode": 0})())
        out = R.check_right_repository(
            {"owner": "acct", "repo": "shared", "ssh_alias": "a"}, "default",
            self._repo(tmp_path))
        assert out["ok"] is False and out["name"] == "not_the_application_repo"
        assert "connect the private repository made for this network's configuration" \
            in out["fix"], out["fix"]

    def test_an_empty_repository_is_accepted(self, lab, tmp_path, monkeypatch):
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "", "stderr": "", "returncode": 0})())
        out = R.check_right_repository(
            {"owner": "o", "repo": "r", "ssh_alias": "a"}, "default",
            self._repo(tmp_path))
        assert out["ok"] is True

    def test_an_unrelated_non_empty_repository_is_refused(self, lab, tmp_path,
                                                          monkeypatch):
        # The remote has refs; the local root commit is a different sha. The
        # mock must answer each git call DIFFERENTLY, or it accidentally
        # reports a shared root and proves nothing.
        #
        # `cat-file -e` must FAIL for the remote's sha. A stub that returns 0
        # for every command is saying "this clone has that commit, and it is
        # an ancestor of HEAD" -- so the unrelated repository would be
        # reported as related, by the fixture rather than by the code. The
        # relatedness test is ancestry now, so the stub has to model ancestry.
        def _run(args, **kw):
            if "ls-remote" in args:
                return type("P", (), {
                    "stdout": "deadbeefdeadbeefdeadbeefdeadbeefdeadbeef\trefs/heads/main\n",
                    "stderr": "", "returncode": 0})()
            if "cat-file" in args:          # we do not have the remote's commit
                return type("P", (), {"stdout": "", "stderr": "", "returncode": 1})()
            if "merge-base" in args:        # and it is on no shared history
                return type("P", (), {"stdout": "", "stderr": "", "returncode": 1})()
            return type("P", (), {"stdout": "cafebabecafebabecafebabe\n",
                                  "stderr": "", "returncode": 0})()

        monkeypatch.setattr(R, "_run", _run)
        out = R.check_right_repository(
            {"owner": "o", "repo": "r", "ssh_alias": "a"}, "default",
            self._repo(tmp_path))
        assert out["ok"] is False
        assert "interleave" in out["fix"]


class TestLsRemoteReadsNoCheckoutsConfiguration:
    def test_c946_ls_remote_runs_in_an_empty_folder_of_its_own(self, monkeypatch):
        """C946: `git ls-remote` ran where the process runs, on the host the application's
        checkout, and read that checkout's git configuration; it now runs in an empty folder
        of its own, with no repository found above it, removed after."""
        seen = []

        def run(args, **kw):
            cwd = kw.get("cwd")
            seen.append({"args": args, "cwd": cwd, "listed": os.listdir(cwd) if cwd else None,
                         "ceiling": (kw.get("env") or {}).get("GIT_CEILING_DIRECTORIES")})
            return subprocess.CompletedProcess(args, 0, "deadbeef\trefs/heads/main\n", "")

        monkeypatch.setattr(R.subprocess, "run", run)
        out = R.check_read({"owner": "o", "repo": "r", "ssh_alias": "a"})
        assert out["ok"] and out["refs"] == 1, out
        (s,) = seen
        assert s["args"] == ["git", "ls-remote", "a:o/r"], s
        assert s["cwd"] and os.path.abspath(s["cwd"]) != os.getcwd() and s["listed"] == [], s
        assert s["ceiling"] == os.path.dirname(os.path.abspath(s["cwd"])), s
        assert not os.path.exists(s["cwd"]), "the folder is removed after"


class TestTheHistoryScanClassifiesLiveness:
    """A dead secret is evidence; a live one is an exposure.

    The plan's gate predates the rotations, when every plaintext password in
    this history was live. Asking somebody to acknowledge publishing a value
    the fleet has already moved away from, in the same breath as one still in
    use, wastes the only attention the gate has.
    """

    # `operator` is BOTH the username and the old password here, which is the
    # collision the liveness test has to survive. A synthetic value, chosen
    # not to coincide with any credential this fleet has ever held.
    OLD = ("hostname r1\n"
           "username operator privilege 15 password 0 operator\n"
           "snmp-server community FixtureCommunityA RO 99\n")
    NEW = ("hostname r1\n"
           "username operator privilege 15 secret 9 $9$fixture$hash\n"
           "snmp-server community FixtureCommunityA RO 99\n")

    def _repo(self, tmp_path):
        work = tmp_path / "config_repo"
        (work / "golden").mkdir(parents=True)
        _git(work, "init", "-q")
        (work / "golden" / "r1.cfg").write_text(self.OLD, encoding="utf-8")
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "before")
        (work / "golden" / "r1.cfg").write_text(self.NEW, encoding="utf-8")
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "after")
        return str(work)

    def test_a_rotated_password_is_dead(self, tmp_path, monkeypatch):
        """And is NOT live merely because the string survives elsewhere.

        The rotated value is also this device's username. Comparing against
        HEAD's raw text reported every router's old password as live — a short
        secret collides with ordinary config text. Liveness is about the value
        still occupying a SECRET POSITION, not about the string appearing.
        """
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        out = R.scan_history_secrets(self._repo(tmp_path), "lab")

        row = next(r for r in out["rows"] if r["kind"] == "user_password")
        assert row["live"] == 0, "the username collision made this live"
        assert row["dead"] == 1

    def test_an_unrotated_community_is_live_and_gated(self, tmp_path,
                                                      monkeypatch):
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        out = R.scan_history_secrets(self._repo(tmp_path), "lab")

        row = next(r for r in out["rows"] if r["kind"] == "snmp_community")
        assert row["live"] == 1 and row["dead"] == 0
        assert out["gated_kinds"] == ["snmp_community"]

    def test_hashes_are_reported_but_never_gated(self, tmp_path, monkeypatch):
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        out = R.scan_history_secrets(self._repo(tmp_path), "lab")

        row = next(r for r in out["rows"] if r["kind"] == "user_secret_hash")
        assert row["recoverable"] is False
        assert "user_secret_hash" not in out["gated_kinds"]

    def test_it_scans_history_not_head(self, tmp_path, monkeypatch):
        """The push publishes every commit, so HEAD is the wrong question."""
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        out = R.scan_history_secrets(self._repo(tmp_path), "lab")

        kinds = {r["kind"] for r in out["rows"]}
        assert "user_password" in kinds, (
            "the plaintext password exists only in an older commit")
        assert out["blobs_scanned"] >= 2

    def test_a_value_in_the_credential_store_counts_as_live(self, tmp_path,
                                                            monkeypatch):
        monkeypatch.setattr("modules.redact.known_secret_values",
                            lambda: {"operator"})
        out = R.scan_history_secrets(self._repo(tmp_path), "lab")
        row = next(r for r in out["rows"] if r["kind"] == "user_password")
        assert row["live"] == 1

    def test_the_preview_reports_counts_and_never_values(self, tmp_path,
                                                         monkeypatch, lab):
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        preview = R.first_push_preview("default", self._repo(tmp_path))

        blob = json.dumps(preview)
        assert "FixtureCommunityA" not in blob, "an SNMP community value leaked"
        assert "$9$fixture$hash" not in blob, "a hash value leaked"
        assert preview["commits"] == 2


class TestAReporterCannotPrintAValue:
    """The rule is unconditional, and cannot depend on knowing which is which.

    A report meant to show SNMP access MODES printed a community, because its
    own regex knew `snmp-server community` and not
    `snmp-server host … version 2c <community>`. The project's redactor
    already knew that shape; the reporter had reimplemented a worse one.

    "Never print a secret value" cannot be conditioned on liveness either. The
    reporter cannot know what it is holding — a dead value and a live one are
    the same string to it — so the rule has to hold before that is known.
    """

    LINES = [
        "snmp-server community FixtureCommunityA RO 99",
        "snmp-server host 203.0.113.10 version 2c FixtureCommunityB",
        "snmp-server host 203.0.113.10 traps version 2c FixtureCommunityC",
        "snmp-server host 203.0.113.10 informs version 2c FixtureCommunityD",
        "username operator privilege 15 password 0 FixtureSecretE",
        "enable secret 9 FixtureSecretF",
    ]
    TOKENS = ["FixtureCommunityA", "FixtureCommunityB", "FixtureCommunityC",
              "FixtureCommunityD", "FixtureSecretE", "FixtureSecretF"]

    def test_describe_line_masks_every_shape(self):
        for line in self.LINES:
            out = R.describe_line(line)
            leaked = [t for t in self.TOKENS if t in out]
            assert not leaked, f"{leaked} survived in {out!r}"

    def test_the_trap_host_forms_are_masked_by_the_redactor(self):
        """The gap: `traps`/`informs` sit between the host and the community.

        The old pattern knew only about `version`, so it masked the keyword
        and published the community — a line that LOOKS handled, which is
        worse than one that plainly is not.
        """
        from modules.redact import redact_positional

        for line, token in (
                ("snmp-server host 203.0.113.10 traps version 2c Tok1", "Tok1"),
                ("snmp-server host 203.0.113.10 informs version 2c Tok2", "Tok2"),
                ("snmp-server host 203.0.113.10 vrf M traps version 2c Tok3", "Tok3"),
                ("snmp-server host 203.0.113.10 version 3 priv Tok4", "Tok4"),
                ("snmp-server host 203.0.113.10 Tok5", "Tok5")):
            out = redact_positional(line)
            assert token not in out, f"{token} survived in {out!r}"

    def test_the_canary_covers_the_trap_host_shape(self):
        """So a future edit that reopens the gap is caught by the canary."""
        from modules.redact import CANARY_LINES, CANARY_TOKENS, redact_positional

        labels = [label for label, _line in CANARY_LINES]
        assert "snmp_trap_host" in labels

        for label, line in CANARY_LINES:
            out = redact_positional(line)
            assert CANARY_TOKENS[label] not in out, label


class TestSnmpAccessModes:
    """RW grants configuration write over SNMP — a path no gate here covers."""

    def _repo(self, tmp_path, body):
        work = tmp_path / "config_repo"
        (work / "golden").mkdir(parents=True)
        _git(work, "init", "-q")
        (work / "golden" / "r1.cfg").write_text(body, encoding="utf-8")
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "seed")
        return str(work)

    def test_read_only_communities_report_all_read_only(self, tmp_path):
        repo = self._repo(tmp_path,
                          "snmp-server community FixtureCommunityA RO 99\n")
        out = R.snmp_access_modes(repo, "HEAD", ["r1"])

        assert out["all_read_only"] is True
        assert out["totals"]["RO"] == 1 and out["totals"]["RW"] == 0
        assert out["per_device"]["r1"]["acl_restricted"] == 1

    def test_a_write_community_is_reported_and_stops_it(self, tmp_path):
        repo = self._repo(tmp_path,
                          "snmp-server community FixtureCommunityA RW\n")
        out = R.snmp_access_modes(repo, "HEAD", ["r1"])

        assert out["all_read_only"] is False
        assert out["totals"]["RW"] == 1

    def test_an_unqualified_community_is_not_assumed_read_only(self, tmp_path):
        """No mode means the device's default, which is RO — but not stated.

        Reporting an unstated default as RO would be inferring the property
        the operator asked to have measured.
        """
        repo = self._repo(tmp_path, "snmp-server community FixtureCommunityA\n")
        out = R.snmp_access_modes(repo, "HEAD", ["r1"])

        assert out["all_read_only"] is False
        assert out["totals"]["unqualified"] == 1

    def test_no_value_appears_in_the_result(self, tmp_path):
        repo = self._repo(tmp_path,
                          "snmp-server community FixtureCommunityA RO 99\n"
                          "snmp-server host 203.0.113.10 traps version 2c "
                          "FixtureCommunityB\n")
        out = R.snmp_access_modes(repo, "HEAD", ["r1"])

        blob = json.dumps(out)
        assert "FixtureCommunityA" not in blob
        assert "FixtureCommunityB" not in blob


class TestPublishIsItsOwnOperationKind:
    """`publish_remote`, not `confirm`.

    The audit should read "published", not "confirmed" — different acts, and a
    reader should not have to infer which. And `service_allowed_operations` is
    keyed on the kind: sharing confirm's would mean a future grant letting a
    service run credential rotation could also let it publish a network's
    history. A grant should not reach further than what it was written for.
    """

    def test_it_is_a_gated_action(self):
        from modules.identity import GATED_ACTIONS
        assert "publish_remote" in GATED_ACTIONS

    def test_identity_and_a_person_are_required_by_default(self):
        from modules.settings_schema import DEFAULTS
        assert DEFAULTS["require_identity_for_publish_remote"] is True
        assert DEFAULTS["require_person_for_publish_remote"] is True

    def test_every_writing_route_is_gated(self):
        """Verify and reading what a push publishes are not: they are how you decide."""
        import ast
        import io as _io

        tree = ast.parse(_io.open("routes/remote.py", encoding="utf-8").read())
        gated, ungated = set(), set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            body = ast.dump(node)
            (gated if "publish_remote" in body else ungated).add(node.name)
        # `adopt` left this file at 7.8 (2026-10-15, no page called it), and today's Remote
        # card's acknowledge, auto_push, status, preview and verify_write on 2026-10-17
        # (P7-21): History › Remote set-up… does each (remote_v2.*), gated publish_remote in
        # modules/route_gates.py except reading what a push publishes.
        assert {"push"} <= gated
        assert {"verify"} <= ungated
        from modules.route_gates import GATES
        for ep in ("remote_v2.connect", "remote_v2.write_probe", "remote_v2.acknowledge",
                   "remote_v2.auto_push", "remote.push"):
            assert GATES[ep].kind == "publish_remote", ep
        assert GATES["remote_v2.publication"].kind == "not_device"


class TestTheAcknowledgementIsBoundToWhatItAcknowledged:
    """Otherwise it carries forward across changes to the thing acknowledged.

    Same failure mode as a template approval surviving a template edit: the
    record says yes, and what it said yes TO has moved.
    """

    def _scan(self, kinds_counts):
        rows = []
        for kind, live in kinds_counts.items():
            rows.append({"device": "r1", "kind": kind, "recoverable": True,
                         "distinct": live, "live": live, "dead": 0})
        return {"rows": rows, "blobs_scanned": 1,
                "gated_kinds": sorted(kinds_counts)}

    def test_it_records_kinds_counts_and_the_commit(self, lab, monkeypatch,
                                                    tmp_path):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 9}))
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc123\n", "stderr": "", "returncode": 0})())

        out = R.acknowledge("default", actor="a@b", actor_kind="person")
        ack = out["acknowledged"]
        assert ack["kinds"] == ["snmp_community"]
        assert ack["counts"] == {"snmp_community": 9}
        assert ack["commit"] == "abc123"
        assert ack["by_kind"] == "person"

    def test_an_unchanged_scan_is_still_covered(self, lab, monkeypatch):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 9}))
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc123\n", "stderr": "", "returncode": 0})())
        R.acknowledge("default", actor="a@b", actor_kind="person")

        assert R.acknowledgement_covers("default")["ok"] is True

    def test_a_new_gated_kind_is_not_covered(self, lab, monkeypatch):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc123\n", "stderr": "", "returncode": 0})())
        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 9}))
        R.acknowledge("default", actor="a@b", actor_kind="person")

        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: self._scan(
            {"snmp_community": 9, "user_password": 1}))
        covers = R.acknowledgement_covers("default")

        assert covers["ok"] is False
        assert covers["new_kinds"] == ["user_password"]
        assert covers["needs"] == "re-acknowledgement"

    def _valued(self, kinds_counts, values):
        out = self._scan(kinds_counts)
        out["live_values"] = [{"kind": k, "fingerprint": fp, "recoverable": True,
                               "devices": devs, "at_head": devs} for k, fp, devs in values]
        return out

    def test_another_copy_of_an_acknowledged_value_is_reported_never_held(self, lab,
                                                                         monkeypatch):
        """The operator, 2026-10-01: r6 received the community eight devices
        already carried, and the count rule held four pushes for four hours."""
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc\n", "stderr": "", "returncode": 0})())
        eight = [f"r{i}" for i in range(1, 9)]
        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: self._valued(
            {"snmp_community": 9}, [("snmp_community", "aaaaaaaaaaaa", eight)]))
        R.acknowledge("default", actor="a@b", actor_kind="person")

        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: self._valued(
            {"snmp_community": 10}, [("snmp_community", "aaaaaaaaaaaa", eight + ["r6"])]))
        covers = R.acknowledgement_covers("default")
        assert covers["ok"] is True and covers["copies"] == ["snmp_community"]

    def test_a_new_value_of_a_known_kind_is_held_naming_it(self, lab, monkeypatch):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc\n", "stderr": "", "returncode": 0})())
        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: self._valued(
            {"snmp_community": 9}, [("snmp_community", "aaaaaaaaaaaa", ["r1"])]))
        R.acknowledge("default", actor="a@b", actor_kind="person")

        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: self._valued(
            {"snmp_community": 9}, [("snmp_community", "aaaaaaaaaaaa", ["r1"]),
                                    ("snmp_community", "bbbbbbbbbbbb", ["r6"])]))
        covers = R.acknowledgement_covers("default")
        assert covers["ok"] is False and list(covers["new_values"]) == ["bbbbbbbbbbbb"]
        assert "snmp_community bbbbbbbbbbbb (in r6)" in covers["reason"]

    def test_an_acknowledgement_before_fingerprints_keeps_the_count_rule_and_says_so(
            self, lab, monkeypatch):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc\n", "stderr": "", "returncode": 0})())
        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 9}))
        R.acknowledge("default", actor="a@b", actor_kind="person")
        cfg = R.load_remote("default")
        del cfg["acknowledged_secrets"]["values"]           # the host's 05:08 record
        R.save_remote("default", cfg)

        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 10}))
        covers = R.acknowledgement_covers("default")
        assert covers["ok"] is False and covers["risen"] == ["snmp_community"]
        assert "predates fingerprints" in covers["reason"]

    def test_a_lower_count_still_carries(self, lab, monkeypatch):
        """Less is being published than was agreed to."""
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc\n", "stderr": "", "returncode": 0})())
        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 9}))
        R.acknowledge("default", actor="a@b", actor_kind="person")

        monkeypatch.setattr(R, "scan_history_secrets",
                            lambda *a, **k: self._scan({"snmp_community": 4}))
        assert R.acknowledgement_covers("default")["ok"] is True

    def test_nothing_acknowledged_is_not_covered(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        covers = R.acknowledgement_covers("default")
        assert covers["ok"] is False
        assert covers["needs"] == "acknowledgement"


class TestAutoPushDoesNotWidenWhatIsPublished:
    """A credential published by an unattended hook cannot be unpublished."""

    def _ready(self, monkeypatch, counts):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "abc\n", "stderr": "", "returncode": 0})())
        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: {
            "rows": [{"device": "r1", "kind": k, "recoverable": True,
                      "distinct": n, "live": n, "dead": 0}
                     for k, n in counts.items()],
            "blobs_scanned": 1, "gated_kinds": sorted(counts)})

    def test_an_ordinary_commit_still_pushes(self, lab, monkeypatch):
        self._ready(monkeypatch, {"snmp_community": 9})
        R.acknowledge("default", actor="a@b", actor_kind="person")
        config = R.load_remote("default")
        config["auto_push"] = True
        R.save_remote("default", config)

        decision = R.auto_push_decision("default")
        assert decision["push"] is True

    def test_a_commit_adding_a_plaintext_password_holds_the_push(
            self, lab, monkeypatch):
        self._ready(monkeypatch, {"snmp_community": 9})
        R.acknowledge("default", actor="a@b", actor_kind="person")
        config = R.load_remote("default")
        config["auto_push"] = True
        R.save_remote("default", config)

        # The new commit introduces a kind nobody acknowledged.
        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: {
            "rows": [{"device": "r1", "kind": "snmp_community",
                      "recoverable": True, "distinct": 9, "live": 9, "dead": 0},
                     {"device": "r1", "kind": "user_password",
                      "recoverable": True, "distinct": 1, "live": 1, "dead": 0}],
            "blobs_scanned": 2, "gated_kinds": ["snmp_community", "user_password"]})

        decision = R.auto_push_decision("default")
        assert decision["push"] is False
        assert decision["held"] is True
        assert decision["new_kinds"] == ["user_password"]

    def test_auto_push_off_means_no_push_and_no_hold(self, lab, monkeypatch):
        self._ready(monkeypatch, {"snmp_community": 9})
        R.acknowledge("default", actor="a@b", actor_kind="person")

        decision = R.auto_push_decision("default")
        assert decision["push"] is False
        assert decision.get("held") is not True

    def test_auto_push_is_offered_only_after_a_successful_push(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        out = R.enable_auto_push("default", actor="a@b")
        assert out["ok"] is False
        assert "only after a successful push" in out["error"]

        config = R.load_remote("default")
        config["last_push"] = {"at": "now", "by": "a@b", "commit": "abc"}
        R.save_remote("default", config)
        assert R.enable_auto_push("default", actor="a@b")["ok"] is True

    def test_the_hook_holds_rather_than_pushing(self, lab, monkeypatch):
        """The hook itself, not just the decision function."""
        from modules.nsot import archive

        self._ready(monkeypatch, {"snmp_community": 9})
        R.acknowledge("default", actor="a@b", actor_kind="person")
        config = R.load_remote("default")
        config["auto_push"] = True
        R.save_remote("default", config)
        monkeypatch.setattr(R, "scan_history_secrets", lambda *a, **k: {
            "rows": [{"device": "r1", "kind": "user_password",
                      "recoverable": True, "distinct": 1, "live": 1, "dead": 0}],
            "blobs_scanned": 1, "gated_kinds": ["user_password"]})

        def _forbidden(*a, **k):
            raise AssertionError("the hook must not push while held")

        monkeypatch.setattr("modules.nsot.repo.git", _forbidden)
        out = archive.push_hook({"repo": "/tmp/x", "list_name": "default"})

        assert out["ok"] is False
        assert out["held"] is True
        assert "re-acknowledge" in out["error"]


class TestPushRefusesUntilItMay:
    def test_it_refuses_without_verification(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        out = R.push("default", actor="a@b")
        assert out["ok"] is False
        assert "not passed verification" in out["error"]

    def test_it_refuses_without_an_acknowledgement(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        config = R.load_remote("default")
        config["verified_at"] = "2026-09-21T00:00:00Z"
        R.save_remote("default", config)

        out = R.push("default", actor="a@b")
        assert out["ok"] is False
        assert out["needs"] == "acknowledgement"


class TestTheWriteProbeIsNotAReadOnlyCheck:
    """It pushes to GitHub. "Reads may be ungated" does not stretch over it.

    The read-only checks — an SSH greeting, a ls-remote, two anonymous HTTPS
    requests — are how somebody decides whether to publish, so gating them
    would mean authorising the thing being evaluated. The write probe is not
    one of them: it publishes no CONTENT, but it is a write to an external
    system, and bundling it into a read-only-sounding endpoint made the
    argument about reads cover a write.
    """

    def _config(self, lab):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")

    def test_verify_does_not_probe_by_default(self, lab, monkeypatch):
        self._config(lab)
        monkeypatch.setattr(R, "check_key_scope",
                            lambda c: {"ok": True, "name": "key"})
        monkeypatch.setattr(R, "check_read", lambda c: {"ok": True, "name": "read"})
        monkeypatch.setattr(R, "check_private",
                            lambda c: {"ok": True, "name": "private"})
        monkeypatch.setattr(R, "check_right_repository",
                            lambda c, l, r: {"ok": True, "name": "right"})

        def _forbidden(config):
            raise AssertionError("the default verify must not write")

        monkeypatch.setattr(R, "check_write_probe", _forbidden)
        out = R.verify("default", "/tmp/x")

        assert out["ok"] is True
        assert out["write_probe_run"] is False
        assert out["ready_to_push"] is False
        assert "separate, gated step" in out["note"]

    def test_read_only_success_does_not_make_it_pushable(self, lab, monkeypatch):
        """verified_at keeps meaning "ready to push", so it is not set."""
        self._config(lab)
        for name in ("check_key_scope", "check_read", "check_private"):
            monkeypatch.setattr(R, name, lambda *a, **k: {"ok": True, "name": name})
        monkeypatch.setattr(R, "check_right_repository",
                            lambda *a, **k: {"ok": True, "name": "right"})
        R.verify("default", "/tmp/x")

        saved = R.load_remote("default")
        assert saved.get("read_verified_at")
        assert not saved.get("verified_at"), "a read-only pass is a weaker claim"

        out = R.push("default", actor="a@b")
        assert out["ok"] is False
        assert "not passed verification" in out["error"]

    def test_the_probe_runs_only_when_asked(self, lab, monkeypatch):
        self._config(lab)
        for name in ("check_key_scope", "check_read", "check_private"):
            monkeypatch.setattr(R, name, lambda *a, **k: {"ok": True, "name": name})
        monkeypatch.setattr(R, "check_right_repository",
                            lambda *a, **k: {"ok": True, "name": "right"})
        ran = []
        monkeypatch.setattr(R, "check_write_probe",
                            lambda c: ran.append(1) or {"ok": True, "name": "write"})

        out = R.verify("default", "/tmp/x", with_write_probe=True)
        assert ran == [1]
        assert out["ready_to_push"] is True
        assert R.load_remote("default")["verified_at"]

    def test_every_verify_records_its_outcome_and_who_asked(self, lab, monkeypatch):
        """The operator, 2026-10-05: History's remote card draws the last Verify from the
        list's record, so a redraw keeps the answer. A failure is recorded too, naming the
        checks that failed, and a later pass replaces it."""
        self._config(lab)
        monkeypatch.setattr(R, "check_key_scope", lambda c: {"ok": True, "name": "key"})
        monkeypatch.setattr(R, "check_read", lambda c: {"ok": False, "name": "read_works",
                                                        "detail": "ls-remote failed",
                                                        "fix": "the key cannot read it."})
        monkeypatch.setattr(R, "check_private", lambda c: {"ok": True, "name": "private"})
        monkeypatch.setattr(R, "check_right_repository", lambda *a: {"ok": True, "name": "right"})
        R.verify("default", "/tmp/x", actor="a@b")
        rec = R.load_remote("default")["last_verify"]
        assert (rec["ok"], rec["by"], rec["write_probe"]) == (False, "a@b", False)
        assert rec["failed"] == [{"name": "read_works", "detail": "ls-remote failed",
                                  "fix": "the key cannot read it."}], "its remedy kept (C1016)"
        assert not R.load_remote("default").get("read_verified_at"), "a failure verifies nothing"
        monkeypatch.setattr(R, "check_read", lambda c: {"ok": True, "name": "read_works"})
        R.verify("default", "/tmp/x", actor="c@d")
        rec = R.load_remote("default")["last_verify"]
        assert (rec["ok"], rec["by"], rec["failed"]) == (True, "c@d", [])

    def test_each_verify_is_kept_and_history_draws_it(self, lab, monkeypatch):
        """C1075: the next Verify overwrote who verified before and what it found. Each is
        kept, newest last and bounded, and History's source draws each with who, which checks
        ran and each failed check's remedy; the card keeps drawing the latest."""
        from types import SimpleNamespace

        from modules import history_sources as HS
        self._config(lab)
        monkeypatch.setattr(R, "check_key_scope", lambda c: {"ok": True, "name": "key"})
        monkeypatch.setattr(R, "check_read", lambda c: {"ok": False, "name": "read_works",
                                                        "detail": "ls-remote failed",
                                                        "fix": "the key cannot read it."})
        monkeypatch.setattr(R, "check_private", lambda c: {"ok": True, "name": "private"})
        monkeypatch.setattr(R, "check_right_repository", lambda *a: {"ok": True, "name": "right"})
        monkeypatch.setattr(R, "check_write_probe", lambda c: {"ok": True, "name": "write"})
        R.verify("default", "/tmp/x", actor="a@b")
        monkeypatch.setattr(R, "check_read", lambda c: {"ok": True, "name": "read_works"})
        R.verify("default", "/tmp/x", actor="c@d", with_write_probe=True)
        saved = R.load_remote("default")
        assert [(v["by"], v["ok"], v["write_probe"]) for v in saved.get("verifies") or []] == [
            ("a@b", False, False), ("c@d", True, True)], "the earlier one kept, oldest first"
        assert saved["last_verify"] == saved["verifies"][-1], "the card's is the latest"

        ctx = {"device": "", "ref": SimpleNamespace(data_dir=str(lab / "default")),
               "since": None, "until": None}
        events = HS.remote_verifies(ctx)["events"]
        assert [(e["kind"], e["who"], e["what"], e["outcome"]) for e in events] == [
            ("remote_verify", "c@d", "Remote verified: every check passed", "ok"),
            ("remote_verify", "a@b", "Remote verify failed: read_works", "failed")]
        assert events[0]["detail"] == "every check, the write probe among them"
        assert events[1]["record"] == [
            ("Checks", "the read-only checks"),
            ("Failed: read_works", "ls-remote failed To fix: the key cannot read it.")]
        assert HS.remote_verifies(dict(ctx, device="r1"))["events"] == [], "the network's"
        assert "remote_verifies" in HS.SOURCES

        for _ in range(R.VERIFIES_KEPT + 3):
            R.verify("default", "/tmp/x", actor="e@f")
        kept = R.load_remote("default")["verifies"]
        assert len(kept) == R.VERIFIES_KEPT and {v["by"] for v in kept} == {"e@f"}, \
            "bounded: the oldest leave first"

    def test_a_record_from_before_verifies_were_kept_gives_its_last(self, lab):
        """Expand, then contract: a record written by the release before keeps `last_verify`
        alone, and History draws that one; no record is no rows, and the read creates
        nothing; an unreadable one is said."""
        folder = lab / "default"
        (folder / R.REMOTE_FILE).write_text(json.dumps({"last_verify": {
            "at": "2026-10-17T23:05:22Z", "by": "a@b", "ok": True, "write_probe": True,
            "failed": []}}))
        assert [v["by"] for v in R.verify_history(str(folder))["rows"]] == ["a@b"]
        assert R.verify_history(str(lab / "absent")) == {"rows": [], "error": ""}
        assert not (lab / "absent").exists(), "a read creates nothing"
        (folder / R.REMOTE_FILE).write_text("{")
        assert R.verify_history(str(folder))["error"] == "remote.json: JSONDecodeError"

    def test_the_write_probe_route_is_gated(self):
        """History › Remote set-up…'s Run the write probe (today's /remote/verify-write until
        7.8, 2026-10-17): gated publish_remote before input, and the probe is its act."""
        import ast
        import inspect

        from modules import remote_setup
        from modules.route_gates import GATES

        assert GATES["remote_v2.write_probe"].kind == "publish_remote"
        dumped = ast.dump(ast.parse(inspect.getsource(remote_setup.write_probe)))
        assert "with_write_probe" in dumped and "True" in dumped

    def test_the_ungated_verify_route_does_not_probe(self):
        import ast
        import io as _io

        tree = ast.parse(_io.open("routes/remote.py", encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "verify":
                dumped = ast.dump(node)
                assert "publish_remote" not in dumped
                assert "with_write_probe" in dumped and "False" in dumped
                break
        else:
            raise AssertionError("no verify route")


class TestNoRemoteJsonMeansNoPush:
    """There is no fallback to the global setting, deliberately.

    A global URL cannot express one repository per network. A second list
    without its own remote.json would push into whatever repository the global
    names — one network's history landing in another's, silently. That is the
    exact failure the per-list design exists to prevent, so leaving a fallback
    would have reintroduced it for precisely the lists not yet configured.
    """

    def test_a_list_without_remote_json_pushes_nothing(self, lab, monkeypatch):
        """Even with a non-empty global setting."""
        from modules.nsot import archive

        monkeypatch.setattr(
            "modules.settings_schema.get_setting",
            lambda key, default=None: {
                "nsot_git_remote_url": "git@github.com:someone/else.git",
                "nsot_git_auto_push": True,
                "nsot_git_branch": "main",
            }.get(key, default))

        def _forbidden(*a, **k):
            raise AssertionError("a list with no remote.json must not push")

        monkeypatch.setattr("modules.nsot.repo.git", _forbidden)
        out = archive.push_hook({"repo": "/tmp/x", "list_name": "default"})

        assert out["ok"] is True
        assert "no remote configured" in out["message"]

    def test_the_hook_reads_no_global_git_setting(self):
        """Structural: the fallback cannot creep back in."""
        import inspect

        from modules.nsot import archive

        source = inspect.getsource(archive.push_hook)
        code = "\n".join(l for l in source.splitlines()
                         if not l.strip().startswith("#"))
        for key in ("nsot_git_remote_url", "nsot_git_auto_push",
                    "nsot_git_branch"):
            assert key not in code, f"{key} is read again"

    def test_an_unknown_list_name_pushes_nothing(self, lab, monkeypatch):
        from modules.nsot import archive

        monkeypatch.setattr("modules.nsot.repo.git", lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("must not push")))
        out = archive.push_hook({"repo": "/tmp/x"})
        assert out["ok"] is True
        assert "nothing pushed" in out["message"]


class TestAListIsNotItsOwnRival:
    """The uniqueness check compared the list against itself.

    `get_current_list_name()` returns the DISPLAY name ("Default") while the
    directory is the slug ("default"), so `slug == list_name` was false for
    the very list being verified — every adopted list failed its own
    uniqueness check, naming itself as the other list that already owns the
    repository. No list could ever pass verification.
    """

    def _repo(self, tmp_path):
        work = tmp_path / "config_repo"
        work.mkdir()
        _git(work, "init", "-q")
        (work / "f").write_text("x", encoding="utf-8")
        _git(work, "add", "-A")
        _git(work, "commit", "-q", "-m", "seed")
        return str(work)

    def test_a_list_passes_against_its_own_remote(self, lab, tmp_path,
                                                  monkeypatch):
        R.adopt("default", ssh_alias="a", owner="acct", repo="nsot-config")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "", "stderr": "", "returncode": 0})())

        out = R.check_right_repository(
            {"owner": "acct", "repo": "nsot-config", "ssh_alias": "a"},
            "default", self._repo(tmp_path))
        assert out["ok"] is True, out

    def test_it_passes_when_called_by_DISPLAY_name(self, lab, tmp_path,
                                                   monkeypatch):
        """The exact shape of the bug: 'Default' vs the 'default' directory."""
        R.adopt("default", ssh_alias="a", owner="acct", repo="nsot-config")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "", "stderr": "", "returncode": 0})())
        # get_list_data_dir is case-insensitive about the list name in this
        # fixture the same way the real one is about slug vs display name.
        import modules.config as config
        real = config.get_list_data_dir
        monkeypatch.setattr(config, "get_list_data_dir",
                            lambda name: real(name.lower()))

        out = R.check_right_repository(
            {"owner": "acct", "repo": "nsot-config", "ssh_alias": "a"},
            "Default", self._repo(tmp_path))
        assert out["ok"] is True, (
            "the list was compared against itself under another spelling")

    def test_a_second_list_naming_the_same_repo_is_refused(self, lab, tmp_path,
                                                           monkeypatch):
        R.adopt("other", ssh_alias="b", owner="acct", repo="nsot-config")
        monkeypatch.setattr(R, "_run", lambda *a, **k: type(
            "P", (), {"stdout": "", "stderr": "", "returncode": 0})())

        out = R.check_right_repository(
            {"owner": "acct", "repo": "nsot-config", "ssh_alias": "a"},
            "default", self._repo(tmp_path))
        assert out["ok"] is False
        assert out["detail"] == "other", "it must name the list that owns it"
        assert "must not share" in out["fix"]


class TestThePublicationGateIsKeyedOnSecretValues:
    """The operator, 2026-10-01, through the REAL scan on a real repository:
    a device receiving a community the fleet already carries publishes no new
    secret and holds nothing; a new community value is held, named by its
    fingerprint and where it appears; no value is ever stored or shown."""

    COMMUNITY = "FixtureCommunityA"

    def _commit(self, repo, name, text):
        (repo / "golden" / f"{name}.cfg").write_text(text, encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", name)

    def _cfg(self, host, community):
        return f"hostname {host}\nsnmp-server community {community} RO 99\n"

    @pytest.fixture
    def repo(self, lab, monkeypatch):
        R.adopt("default", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr("modules.redact.known_secret_values", lambda: set())
        work = lab / "default" / "config_repo"
        (work / "golden").mkdir(parents=True)
        _git(work, "init", "-q")
        for host in ("r1", "r2"):
            self._commit(work, host, self._cfg(host, self.COMMUNITY))
        R.acknowledge("default", actor="a@b", actor_kind="person", repo_dir=str(work))
        return work

    def test_the_acknowledgement_names_each_secret_by_fingerprint_and_where(self, repo):
        ack = R.load_remote("default")["acknowledged_secrets"]
        (fp, v), = ack["values"].items()
        assert v["kind"] == "snmp_community" and v["devices"] == ["r1", "r2"]
        assert len(fp) == 12 and self.COMMUNITY not in json.dumps(R.load_remote("default"))
        assert fp != R.secret_fingerprint("snmp_community", self.COMMUNITY, "00" * 16), \
            "salted: not the bare hash a guess could be checked against"

    def test_another_device_carrying_the_same_community_holds_nothing(self, repo):
        self._commit(repo, "r6", self._cfg("r6", self.COMMUNITY))
        covers = R.acknowledgement_covers("default", str(repo))
        assert covers["ok"] is True and covers["copies"] == ["snmp_community"]
        cfg = R.load_remote("default")
        cfg["auto_push"] = True
        R.save_remote("default", cfg)
        assert R.auto_push_decision("default", str(repo))["push"] is True

    def test_a_new_community_value_is_held_naming_its_fingerprint_and_device(self, repo):
        self._commit(repo, "r6", self._cfg("r6", "FixtureCommunityB"))
        covers = R.acknowledgement_covers("default", str(repo))
        assert covers["ok"] is False
        (fp, v), = covers["new_values"].items()
        assert v["devices"] == ["r6"] and f"snmp_community {fp} (in r6)" in covers["reason"]
        assert "FixtureCommunityB" not in json.dumps(covers)

    def test_the_salt_survives_the_acknowledgement(self, repo):
        """acknowledge() re-reads after the scan created the salt: saving its
        earlier copy would drop the salt and every fingerprint would change."""
        salt = R.load_remote("default")["ack_salt"]
        R.acknowledge("default", actor="a@b", actor_kind="person", repo_dir=str(repo))
        assert R.load_remote("default")["ack_salt"] == salt
        assert R.acknowledgement_covers("default", str(repo))["ok"] is True
