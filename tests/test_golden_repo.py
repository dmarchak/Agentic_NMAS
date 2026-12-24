"""The golden config repository: one write path, committed immediately.

Covers the Phase 2 acceptance criteria — one call is one commit, unchanged
devices create no commit, timestamps live in git rather than the file, renames
preserve history through ``git log --follow``, and concurrent writers do not
collide on ``.git/index.lock``.
"""

import os
import subprocess
import threading

import pytest

from modules.nsot import manifest as M
from modules.nsot import repo as R

from tests.js_source import read_shipped

pytestmark = pytest.mark.skipif(
    subprocess.run(["git", "--version"], capture_output=True).returncode != 0,
    reason="git is not available",
)


@pytest.fixture
def lab(tmp_path, monkeypatch, intent_matches):
    """An isolated list directory with a settings stub."""
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: {
                            "nsot_git_author_name": "NMAS",
                            "nsot_git_author_email": "nmas@localhost",
                            "nsot_device_tag_retention": 50,
                        }.get(key, default))
    list_dir = tmp_path / "lab"
    list_dir.mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
    return str(list_dir / "config_repo")


def _seed(list_name, items, **kw):
    """Onboard devices into a fresh test repo.

    Named for what it does. These fixtures ARE onboarding — a new repo has an
    empty manifest — so they pass `allow_new=True` explicitly, and the flag
    lives in one place rather than being implied by a default. Tests that
    exercise resolution or refusal call `R.save_golden` directly.
    """
    kw.setdefault("allow_new", True)
    # A Save All here captures the test's whole fleet, which is the items it
    # passes: coverage is stated, because a Save All that committed without it
    # took a baseline with devices skipped (C91), and these tests had pinned it.
    if kw.get("source") == "save_all":
        kw.setdefault("inventory_size", len(items))
    return R.save_golden(list_name, items, **kw)

def _item(name="R1", body="hostname R1\n", ip="203.0.113.1", nb_id=42):
    return R.GoldenItem(name, body, ip, netbox_id=nb_id, platform="cisco_ios")


def _commit_count(repo):
    rc, out, _ = R.git(repo, "rev-list", "--count", "HEAD")
    return int(out) if rc == 0 else 0


class TestOneCallOneCommit:
    def test_single_device_creates_one_commit(self, lab):
        result = _seed("Lab", [_item()])
        assert result["ok"] and result["commit"]
        assert result["changed"] == ["R1"]

    def test_save_all_is_one_commit_not_n(self, lab):
        """A nine-device Save All is one network-wide snapshot."""
        R.init_repo(lab)                       # so `before` excludes the init commit
        items = [_item(f"R{i}", f"hostname R{i}\n", f"203.0.113.{i}", nb_id=i)
                 for i in range(1, 10)]
        before = _commit_count(lab)
        result = _seed("Lab", items, source="save_all")
        assert len(result["changed"]) == 9
        assert _commit_count(lab) == before + 1

    def test_unchanged_device_creates_no_commit(self, lab):
        _seed("Lab", [_item()])
        after_first = _commit_count(lab)
        result = _seed("Lab", [_item()])
        assert result["commit"] == ""
        assert result["unchanged"] == ["R1"]
        assert _commit_count(lab) == after_first

    def test_acceptance_two_saves_one_changed(self, lab):
        """Three devices twice, one changed the second time → exactly two commits."""
        items = [_item("R1", "hostname R1\n", "203.0.113.1", 1),
                 _item("R3", "hostname R3\n", "203.0.113.3", 3),
                 _item("S3", "hostname S3\n", "203.0.113.13", 13)]
        first = _seed("Lab", items, source="save_all")
        assert len(first["changed"]) == 3
        assert sum(1 for t in first["tags"] if t.startswith("golden/")) == 3
        assert sum(1 for t in first["tags"] if t.startswith("baseline/")) == 1

        items[1] = _item("R3", "hostname R3\n ip routing\n", "203.0.113.3", 3)
        second = _seed("Lab", items, source="save_all")
        assert second["changed"] == ["R3"]
        assert second["unchanged"] == ["R1", "S3"]
        assert _commit_count(lab) == 3          # init + two golden commits


class TestFileContent:
    def test_one_stable_header_line(self, lab):
        _seed("Lab", [_item()])
        content = read_shipped(os.path.join(lab, "golden", "R1.cfg"))
        assert content.startswith("! Golden config — R1 (203.0.113.1)")

    def test_no_saved_or_source_headers(self, lab):
        """They created a diff on every save even when nothing changed."""
        _seed("Lab", [_item()])
        content = read_shipped(os.path.join(lab, "golden", "R1.cfg"))
        assert "! Saved:" not in content
        assert "! Source:" not in content

    def test_identical_config_produces_identical_file(self, lab):
        _seed("Lab", [_item()])
        first = read_shipped(os.path.join(lab, "golden", "R1.cfg"))
        _seed("Lab", [_item()])
        assert read_shipped(os.path.join(lab, "golden", "R1.cfg")) == first


class TestTrailersAndTags:
    def test_trailers_carry_provenance(self, lab):
        _seed("Lab", [_item()], source="pipeline", actor="operator",
                      pipeline_id="cfg-7f3a")
        _rc, out, _ = R.git(lab, "log", "-1", "--format=%B")
        assert "Source: pipeline" in out
        assert "Actor: operator" in out
        assert "Pipeline-Id: cfg-7f3a" in out
        assert "Device-Id: nb:42" in out
        assert "Device-Name: R1" in out

    def test_tags_are_utc_without_colons(self, lab):
        result = _seed("Lab", [_item()])
        tag = result["tags"][0]
        assert tag.startswith("golden/R1/") and tag.endswith("Z")
        assert ":" not in tag

    def test_baseline_tag_on_save_all(self, lab):
        result = _seed("Lab", [_item()], source="save_all")
        assert any(t.startswith("baseline/") for t in result["tags"])

    def test_single_manual_save_has_no_baseline_tag(self, lab):
        result = _seed("Lab", [_item()], source="manual")
        assert not any(t.startswith("baseline/") for t in result["tags"])


class TestRenamePreservesHistory:
    """The acceptance test: git log --follow must survive a rename."""

    def test_follow_returns_pre_rename_commits(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        _seed("Lab", [_item("R1", "hostname R1\n ip routing\n")])

        # An inventory refresh notices the rename — manifest only, no git.
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        assert len(M.pending_renames(lab)) == 1

        _seed("Lab", [_item("R1-CORE", "hostname R1-CORE\n ip routing\n")])

        history = R.golden_history(lab, "R1-CORE")
        assert len(history) >= 3, "history did not survive the rename"
        assert any(h["source"] == "rename" for h in history)
        subjects = [h["subject"] for h in history]
        assert any("R1 → R1-CORE" in s for s in subjects)

    def test_rename_is_its_own_commit(self, lab):
        """A rename mixed with content edits defeats git's rename detection."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        _seed("Lab", [_item("R1-CORE", "hostname R1-CORE\n")])

        _rc, out, _ = R.git(lab, "log", "--format=%s")
        subjects = out.splitlines()
        rename_subjects = [s for s in subjects if s.startswith("rename:")]
        assert len(rename_subjects) == 1
        # The rename commit moves one path pair and edits no config. It also
        # carries .nsot/manifest.json — the identity mapping has to travel with
        # the move or a restore at this commit cannot resolve the new name.
        _rc, files, _ = R.git(lab, "show", "--name-status", "--format=",
                              f"HEAD~{subjects.index(rename_subjects[0])}")
        statuses = dict(reversed(ln.split("\t", 1)) for ln in files.splitlines())
        golden = {p: st for p, st in statuses.items() if p.startswith("golden/")}
        assert len(golden) == 1, f"rename commit touched {golden}"
        assert next(iter(golden.values())).startswith("R"), "not detected as a rename"
        assert statuses.get(".nsot/manifest.json") == "M"

    def test_old_file_is_gone_after_rename(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        _seed("Lab", [_item("R1-CORE", "hostname R1-CORE\n")])
        assert not os.path.exists(os.path.join(lab, "golden", "R1.cfg"))
        assert os.path.exists(os.path.join(lab, "golden", "R1-CORE.cfg"))

    def test_manifest_resolves_both_names_while_pending(self, lab):
        """The golden config must stay reachable under either name."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        assert M.find_by_name(lab, "R1")[0] == "nb:42"
        assert M.find_by_name(lab, "R1-CORE")[0] == "nb:42"

    def test_refresh_does_not_commit(self, lab):
        """Amendment 1: recording a rename must not create a commit."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        before = _commit_count(lab)
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        assert _commit_count(lab) == before


class TestHistoryReading:
    def test_history_reports_source_and_actor(self, lab):
        _seed("Lab", [_item()], source="ai", actor="ai-agent")
        entry = R.golden_history(lab, "R1")[0]
        assert entry["source"] == "ai" and entry["actor"] == "ai-agent"
        assert entry["timestamp"]                  # from the commit, not file mtime

    def test_golden_at_returns_the_old_version(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        first_sha = R.golden_history(lab, "R1")[0]["sha"]
        _seed("Lab", [_item("R1", "hostname R1\n ip routing\n")])
        old = R.golden_at(lab, "R1", first_sha)
        assert "ip routing" not in old
        assert "ip routing" in R.golden_at(lab, "R1", "HEAD")

    def test_devices_at_lists_the_tagged_tree(self, lab):
        items = [_item("R1", "a\n", "203.0.113.1", 1), _item("R2", "b\n", "203.0.113.2", 2)]
        result = _seed("Lab", items, source="save_all")
        baseline = next(t for t in result["tags"] if t.startswith("baseline/"))
        assert set(R.devices_at(lab, baseline)) == {"R1", "R2"}

    def test_baselines_are_listed_newest_first(self, lab):
        _seed("Lab", [_item("R1", "a\n", "203.0.113.1", 1)], source="save_all")
        _seed("Lab", [_item("R1", "b\n", "203.0.113.1", 1)], source="save_all")
        baselines = R.list_baselines(lab)
        assert len(baselines) == 2, "two save_all runs must yield two baseline tags"
        assert all("tag" in b and "created" in b for b in baselines)


class TestCiNotes:
    def test_note_attaches_to_the_exact_commit(self, lab):
        result = _seed("Lab", [_item()])
        sha = result["commit"]
        assert R.add_ci_note(lab, sha, "verify-ospf", 17, "SUCCESS",
                             "http://ci.invalid/17")["ok"]
        note = R.get_ci_note(lab, sha)
        assert note["job"] == "verify-ospf" and note["result"] == "SUCCESS"

    def test_absent_note_returns_none(self, lab):
        result = _seed("Lab", [_item()])
        assert R.get_ci_note(lab, result["commit"]) is None


class TestRobustness:
    def test_concurrent_saves_do_not_collide(self, lab):
        """Two threads calling save_golden must not hit .git/index.lock."""
        R.init_repo(lab)
        errors, results = [], []

        def worker(n):
            try:
                results.append(_seed(
                    "Lab", [_item(f"R{n}", f"hostname R{n}\n", f"203.0.113.{n}", n)]))
            except Exception as exc:          # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in (1, 2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        assert errors == []
        assert all(r["ok"] for r in results), [r.get("error") for r in results]
        assert _commit_count(lab) == 3          # init + two commits

    def test_stale_index_lock_is_cleared(self, lab):
        import time as _time
        R.init_repo(lab)
        lock_path = os.path.join(lab, ".git", "index.lock")
        open(lock_path, "w").close()
        old = _time.time() - (R.STALE_LOCK_SECONDS + 60)
        os.utime(lock_path, (old, old))

        result = _seed("Lab", [_item()])
        assert result["ok"], result.get("error")
        assert not os.path.exists(lock_path)

    def test_fresh_lock_is_not_removed(self, lab):
        R.init_repo(lab)
        lock_path = os.path.join(lab, ".git", "index.lock")
        open(lock_path, "w").close()
        R._clear_stale_lock(lab)
        assert os.path.exists(lock_path), "a live lock was removed"
        os.remove(lock_path)

    def test_tag_retention_prunes_device_tags_only(self, lab, monkeypatch):
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 3,
                            }.get(key, default))
        for i in range(6):
            _seed("Lab", [_item("R1", f"hostname R1\n line {i}\n")],
                          source="save_all")

        _rc, device_tags, _ = R.git(lab, "tag", "--list", "golden/R1/*")
        _rc, baseline_tags, _ = R.git(lab, "tag", "--list", "baseline/*")
        assert len([t for t in device_tags.splitlines() if t]) == 3
        assert len([t for t in baseline_tags.splitlines() if t]) == 6, \
            "baseline tags must never be pruned"

    def test_commits_survive_tag_pruning(self, lab, monkeypatch):
        monkeypatch.setattr("modules.settings_schema.get_setting",
                            lambda key, default=None: {
                                "nsot_git_author_name": "NMAS",
                                "nsot_git_author_email": "nmas@localhost",
                                "nsot_device_tag_retention": 2,
                            }.get(key, default))
        for i in range(5):
            _seed("Lab", [_item("R1", f"hostname R1\n line {i}\n")])
        assert len(R.golden_history(lab, "R1")) == 5


class TestGitignoreReachesExistingRepos:
    """A rule added after a repo exists must still reach that repo.

    The live lab repo was created with a two-line ``.gitignore`` and never got
    ``.nsot/migration-backup/`` — because ``init_repo()`` wrote the file only
    when absent, and later only ``init_repo()`` called the append-if-missing
    helper. Result: nine migration backups committed into version control, and
    ``.nsot/migrated.json`` showing as untracked. This is the fifth instance of
    one shape in this project, so it gets a test of its own.
    """

    def _gitignore(self, repo):
        with open(os.path.join(repo, ".gitignore"), encoding="utf-8") as fh:
            return [ln.strip() for ln in fh if ln.strip()]

    def test_a_fresh_repo_carries_every_rule(self, lab):
        R.init_repo(lab)
        assert set(R.GITIGNORE_RULES) <= set(self._gitignore(lab))

    def test_a_stale_gitignore_is_topped_up_on_next_touch(self, lab):
        """The live case: the repo predates the rules."""
        R.init_repo(lab)
        path = os.path.join(lab, ".gitignore")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("*.swp\n*.tmp\n")           # the repo as it was created

        R.git(lab, "status", "--porcelain")      # any touch at all, even a read

        rules = self._gitignore(lab)
        assert ".nsot/migration-backup/" in rules
        assert ".nsot/migrated.json" in rules
        assert ".nsot/staging/" in rules

    def test_top_up_preserves_operator_additions(self, lab):
        R.init_repo(lab)
        path = os.path.join(lab, ".gitignore")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("*.swp\n# my own rule\nscratch/\n")

        R.git(lab, "status", "--porcelain")

        rules = self._gitignore(lab)
        assert "scratch/" in rules and "# my own rule" in rules
        assert set(R.GITIGNORE_RULES) <= set(rules)

    def test_it_is_idempotent(self, lab):
        R.init_repo(lab)
        R.git(lab, "status", "--porcelain")
        first = self._gitignore(lab)
        for _ in range(3):
            R.git(lab, "status", "--porcelain")
        assert self._gitignore(lab) == first

    def test_a_non_repo_directory_is_left_alone(self, lab, tmp_path):
        """Hygiene must not create files in a directory that is not a repo."""
        plain = tmp_path / "not-a-repo"
        plain.mkdir()
        R.ensure_repo_hygiene(str(plain))
        assert os.listdir(plain) == []

    def test_migration_backups_are_ignored_not_committed(self, lab):
        """What the live repo got wrong, end to end."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        backup = os.path.join(lab, ".nsot", "migration-backup")
        os.makedirs(backup, exist_ok=True)
        with open(os.path.join(backup, "golden_configs-R1.cfg"), "w",
                  encoding="utf-8") as fh:
            fh.write("! backup\n")

        _seed("Lab", [_item("R1", "hostname R1\n ip routing\n")])

        _rc, tracked, _ = R.git(lab, "ls-files", ".nsot/migration-backup")
        assert tracked.strip() == "", "a migration backup reached version control"


class TestManifestTravelsWithTheCommit:
    """A clone or bundle restore must carry the identity mapping.

    Without ``.nsot/manifest.json`` at the restored commit,
    ``_find_golden_config_file()`` finds no entry and falls through to the
    deprecated legacy header scan — which reads ``golden_configs/``, a
    directory a restore does not recreate.
    """

    def _tracked_at_head(self, repo):
        _rc, out, _ = R.git(repo, "show", "--name-only", "--format=", "HEAD")
        return out.split()

    def test_golden_commit_carries_the_manifest(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        assert ".nsot/manifest.json" in self._tracked_at_head(lab)

    def test_rename_commit_carries_the_manifest(self, lab):
        """The bug: the manifest was updated *after* the rename commit, so the
        commit that moved the file did not record where it moved to."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        R.apply_pending_renames(lab)

        _rc, subject, _ = R.git(lab, "log", "-1", "--format=%s")
        assert subject.startswith("rename:")
        assert ".nsot/manifest.json" in self._tracked_at_head(lab)

    def test_the_manifest_at_the_rename_commit_names_the_new_file(self, lab):
        import json
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        R.apply_pending_renames(lab)

        _rc, blob, _ = R.git(lab, "show", "HEAD:.nsot/manifest.json")
        entry = json.loads(blob)["devices"]["nb:42"]
        assert entry["name"] == "R1-CORE"
        assert entry["golden"] == "golden/R1-CORE.cfg"
        assert entry["pending_rename"] is None

    def test_the_manifest_is_never_left_uncommitted(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        M.record_pending_rename(lab, "nb:42", "R1-CORE")
        R.apply_pending_renames(lab)
        _rc, status, _ = R.git(lab, "status", "--porcelain", ".nsot/manifest.json")
        assert status.strip() == ""

    def test_a_template_commit_does_not_touch_the_manifest(self, lab):
        """Confirming the other half: save_templates has no business changing
        identity, so a template commit must not carry a manifest diff."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        _rc, before, _ = R.git(lab, "rev-parse", "HEAD:.nsot/manifest.json")

        os.makedirs(os.path.join(lab, "templates"), exist_ok=True)
        with open(os.path.join(lab, "templates", "x.j2"), "w", encoding="utf-8") as fh:
            fh.write("hostname {{ hostname }}\n")
        R.save_templates("Lab", ["x.j2"])

        _rc, after, _ = R.git(lab, "rev-parse", "HEAD:.nsot/manifest.json")
        assert before == after
        _rc, subject, _ = R.git(lab, "log", "-1", "--format=%s")
        assert subject.startswith("template:")


class TestIdentityIsResolvedNotMinted:
    """``save_golden`` minted an identity when handed an item without one.

    One line — ``identity = item.identity or _manifest.new_device_uid()`` — and
    it meant a caller that simply *forgot* to pass an identity got a brand-new
    device instead of an error. The first successful deploy did exactly that:
    s4 gained a second manifest entry, with an empty platform, for a device the
    manifest had known since migration.

    A function that creates identity when none is supplied will always mask a
    caller that forgot to supply it. Same shape as intent derived from current
    state — the fallback is indistinguishable from the correct answer, so the
    bug cannot surface.
    """

    def _entries(self, repo):
        return M.load(repo)["devices"]

    def test_a_second_save_without_identity_reuses_the_first(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        assert len(self._entries(lab)) == 1

        _seed("Lab", [R.GoldenItem("R1", "hostname R1\n ip routing\n",
                                           "203.0.113.1", platform="cisco_ios")])
        assert len(self._entries(lab)) == 1, "a second entry was minted"

    def test_it_matches_on_management_ip(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        identity = next(iter(self._entries(lab)))
        _seed("Lab", [R.GoldenItem("R1-renamed-in-csv", "hostname R1\n x\n",
                                           "203.0.113.1", platform="cisco_ios")])
        assert list(self._entries(lab)) == [identity]

    def test_it_matches_on_hostname_when_the_ip_is_absent(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        identity = next(iter(self._entries(lab)))
        _seed("Lab", [R.GoldenItem("R1", "hostname R1\n y\n", platform="cisco_ios")])
        assert list(self._entries(lab)) == [identity]

    def test_allow_new_false_refuses_an_unknown_device(self, lab):
        result = R.save_golden("Lab", [R.GoldenItem("BRAND-NEW", "hostname X\n",
                                                    "203.0.113.99", platform="cisco_ios")],
                               allow_new=False)
        assert result["ok"] is False
        assert "not in the manifest" in result["error"]
        assert self._entries(lab) == {}

    def test_the_refusal_says_what_to_do(self, lab):
        result = R.save_golden("Lab", [R.GoldenItem("BRAND-NEW", "hostname X\n", platform="cisco_ios")],
                               allow_new=False)
        assert "Onboard it first" in result["error"]
        # It named "allow_new=True" and the Add Device form until C102
        # removed that form: a refusal pointing at a control that does not
        # exist sends the reader looking for it.
        assert "Add Device" not in result["error"]
        assert "adopt" in result["error"]
        assert "onboarding wizard" in result["error"], (
            "the refusal must name where an identity IS created")

    def test_allow_new_true_still_onboards(self, lab):
        """Minting happens in exactly one place, and it still happens there."""
        result = R.save_golden("Lab", [R.GoldenItem("BRAND-NEW", "hostname X\n",
                                                    "203.0.113.99", platform="cisco_ios")],
                               allow_new=True)
        assert result["ok"] is True
        assert len(self._entries(lab)) == 1

    def test_an_explicit_identity_always_wins(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n", nb_id=42)])
        _seed("Lab", [_item("R1", "hostname R1\n z\n", nb_id=42)])
        assert list(self._entries(lab)) == ["nb:42"]


class TestTwoConsecutiveDeploysMakeOneEntry:
    """The regression the first successful deploy introduced, pinned.

    Verification check 3 — "no duplicate device entries in the manifest" —
    went red after a deploy succeeded, which is a pointed place for it to
    appear.
    """

    def _deploy_like_save(self, lab, body):
        """What stage 8.5 does: an inventory row with no device_uid."""
        from modules.nsot import manifest as _m

        netbox_id, device_uid = None, ""
        if not _m.identity_for(netbox_id, device_uid):
            existing, _e = _m.find_by_ip(lab, "203.0.113.24")
            if not existing:
                existing, _e = _m.find_by_name(lab, "s4")
            if existing and existing.startswith("uid:"):
                device_uid = existing.split(":", 1)[1]
        return _seed("Lab", [R.GoldenItem("s4", body, "203.0.113.24",
                                                  netbox_id=netbox_id,
                                                  device_uid=device_uid, platform="cisco_ios")],
                             source="pipeline", allow_new=False)

    def test_one_entry_after_two_deploys(self, lab):
        # Migration-equivalent first record, with a platform.
        M.upsert_device(lab, "uid:seeded-s4", "s4", "203.0.113.24",
                        platform="cisco_ios", golden="golden/s4.cfg")

        first = self._deploy_like_save(lab, "hostname s4\n description one\n")
        second = self._deploy_like_save(lab, "hostname s4\n description two\n")

        assert first["ok"] and second["ok"]
        entries = M.load(lab)["devices"]
        assert list(entries) == ["uid:seeded-s4"], f"duplicated: {list(entries)}"

    def test_the_platform_survives_the_deploys(self, lab):
        M.upsert_device(lab, "uid:seeded-s4", "s4", "203.0.113.24",
                        platform="cisco_ios", golden="golden/s4.cfg")
        self._deploy_like_save(lab, "hostname s4\n description one\n")
        self._deploy_like_save(lab, "hostname s4\n description two\n")
        assert M.load(lab)["devices"]["uid:seeded-s4"]["platform"] == "cisco_ios"


class TestReadsNeverCommit:
    """Hygiene appends on access; only a write path commits.

    ``ensure_repo_hygiene()`` runs inside ``git()``, which every read goes
    through. If it committed as well as appended, a read would create commits —
    the GET-writes-to-git problem one level down, and harder to see, because it
    would be a side effect of a *library* call rather than a route.

    So the split is deliberate: append on access, commit only from
    ``init_repo()``, which is reached solely from ``save_golden()``,
    ``_commit_paths()``, ``apply_pending_renames()`` and ``migrate.apply()``.
    """

    def _count(self, repo):
        rc, out, _ = R.git(repo, "rev-list", "--count", "HEAD")
        return int(out) if rc == 0 else 0

    def _degrade(self, repo):
        with open(os.path.join(repo, ".gitignore"), "w", encoding="utf-8") as fh:
            fh.write("*.swp\n")

    def test_a_read_appends_but_does_not_commit(self, lab):
        _seed("Lab", [_item()])
        before = self._count(lab)
        self._degrade(lab)

        R.git(lab, "status", "--porcelain")
        R.git(lab, "log", "--oneline", "-1")
        R.golden_history(lab, "R1")

        assert self._count(lab) == before, "a read path created a commit"
        with open(os.path.join(lab, ".gitignore"), encoding="utf-8") as fh:
            assert ".nsot/migrated.json" in fh.read(), "hygiene did not append"

    def test_hygiene_itself_never_commits(self, lab):
        _seed("Lab", [_item()])
        before = self._count(lab)
        self._degrade(lab)
        R.ensure_repo_hygiene(lab)
        assert self._count(lab) == before

    def test_the_next_write_path_folds_it_in(self, lab):
        """Left dirty by a read, committed by the next real write."""
        _seed("Lab", [_item()])
        self._degrade(lab)
        R.git(lab, "status", "--porcelain")

        R.init_repo(lab)          # what every write path calls first

        rc, status, _ = R.git(lab, "status", "--porcelain", "--", ".gitignore")
        assert status.strip() == ""
        rc, subject, _ = R.git(lab, "log", "-1", "--format=%s")
        assert subject == "repo: update .gitignore"

    def test_the_top_up_commit_touches_only_gitignore(self, lab):
        _seed("Lab", [_item()])
        self._degrade(lab)
        R.init_repo(lab)
        rc, files, _ = R.git(lab, "show", "--name-only", "--format=", "HEAD")
        assert files.split() == [".gitignore"]

    def test_init_repo_is_idempotent_once_clean(self, lab):
        _seed("Lab", [_item()])
        R.init_repo(lab)
        before = self._count(lab)
        R.init_repo(lab)
        R.init_repo(lab)
        assert self._count(lab) == before


class TestMintingIsNotReachableFromTheResolver:
    """A wrong identity is indistinguishable from a new device.

    So a resolver that can create cannot tell them apart, and the rule is not
    "verify identities" — it is that **minting must not be reachable from a
    path that thinks it is resolving**. ``resolve_identity()`` cannot create;
    ``adopt_identity()`` is named for what it does and is called only by a
    caller that has decided this is a new device.

    The failure this prevents, observed on the live lab: ``devices.csv`` and
    the manifest held different uid sets — migration minted into both
    independently — so six of nine devices carried a CSV ``device_uid`` naming
    nothing. Every deploy supplied one, the resolver trusted it because a
    supplied identity looked like a resolved one, and a second manifest entry
    appeared for a device that already had one.
    """

    def _entries(self, repo):
        return M.load(repo)["devices"]

    def test_a_well_formed_unknown_identity_resolves_by_address(self, lab):
        """The live case: a CSV uid the manifest has never held."""
        _seed("Lab", [_item("R1", "hostname R1\n")])
        original = next(iter(self._entries(lab)))

        stranger = R.GoldenItem("R1", "hostname R1\n ip routing\n",
                                "203.0.113.1",
                                device_uid="11111111-2222-3333-4444-555555555555", platform="cisco_ios")
        assert stranger.identity.startswith("uid:")
        result = R.save_golden("Lab", [stranger], allow_new=False)

        assert result["ok"] is True
        assert list(self._entries(lab)) == [original], (
            "a uid naming nothing created a second entry")

    def test_the_same_with_allow_new_creates_exactly_once(self, lab):
        brand_new = R.GoldenItem("BRAND-NEW", "hostname X\n", "203.0.113.99",
                                 device_uid="11111111-2222-3333-4444-555555555555", platform="cisco_ios")
        R.save_golden("Lab", [brand_new], allow_new=True)
        assert len(self._entries(lab)) == 1

        R.save_golden("Lab", [R.GoldenItem("BRAND-NEW", "hostname X\n y\n",
                                           "203.0.113.99", platform="cisco_ios")], allow_new=True)
        assert len(self._entries(lab)) == 1, "the second save created another"

    def test_a_csv_uid_that_names_nothing_never_becomes_an_entry(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n")])
        before = set(self._entries(lab))

        for _ in range(3):
            _seed("Lab", [R.GoldenItem(
                "R1", f"hostname R1\n x{_}\n", "203.0.113.1",
                device_uid="deadbeef-0000-0000-0000-000000000000", platform="cisco_ios")],
                allow_new=False)

        assert set(self._entries(lab)) == before

    def test_resolve_identity_cannot_create(self):
        """The structural guarantee, asserted on the code itself."""
        import inspect
        source = inspect.getsource(R.resolve_identity)
        assert "new_device_uid" not in source
        assert "upsert_device" not in source

    def test_adopt_identity_is_the_only_other_door(self):
        import inspect
        assert "new_device_uid" in inspect.getsource(R.adopt_identity)

    def test_adopt_identity_mints_a_new_uid_each_time_it_is_given_none(self):
        """With no NetBox id and no uid, each adoption is a NEW device: two mints never
        share an identity."""
        a = R.adopt_identity(hostname="bp1", mgmt_ip="192.0.2.31")
        b = R.adopt_identity(hostname="bp2", mgmt_ip="2001:db8::32")
        assert a.startswith("uid:") and b.startswith("uid:") and a != b, (a, b)
        assert len(a) == len("uid:") + 36, a

    def test_adopt_identity_keeps_the_netbox_id_or_the_uid_it_is_given(self):
        """An identity the device already has is the one it gets: its NetBox id first, else
        its uid (`manifest.identity_for`), never a new mint."""
        assert R.adopt_identity(28, hostname="s5", mgmt_ip="192.0.2.15") == "nb:28"
        assert R.adopt_identity(None, "uid:abc", hostname="s5", mgmt_ip="") == "uid:abc"
        assert R.adopt_identity(28, "uid:abc", hostname="s5", mgmt_ip="") == "nb:28"

    def test_a_supplied_identity_the_manifest_holds_is_honoured(self, lab):
        """The narrowing must not break the legitimate case.

        A device whose CSV uid DOES match its manifest identity must resolve
        through that identity, not fall back to an address lookup that happens
        to agree.
        """
        # No NetBox id, so the manifest holds a minted uid.
        _seed("Lab", [R.GoldenItem("R1", "hostname R1\n", "203.0.113.1", platform="cisco_ios")])
        identity = next(iter(self._entries(lab)))
        assert identity.startswith("uid:")

        # Same uid, but a different address and name — only the identity can
        # resolve this, so an address fallback would create a second entry.
        supplied = R.GoldenItem("R1-renamed", "hostname R1\n y\n",
                                "203.0.113.200",
                                device_uid=identity.split(":", 1)[1], platform="cisco_ios")
        result = R.save_golden("Lab", [supplied], allow_new=False)

        assert result["ok"] is True
        assert list(self._entries(lab)) == [identity]

    def test_a_known_identity_still_wins(self, lab):
        _seed("Lab", [_item("R1", "hostname R1\n", nb_id=42)])
        _seed("Lab", [_item("R1", "hostname R1\n z\n", nb_id=42)])
        assert list(self._entries(lab)) == ["nb:42"]

class TestSaveGoldenRefusesToLoseSections:
    """The content guard, at the chokepoint rather than in one caller.

    The credential rotation replaced r1's and r2's goldens with a two-line
    fragment — the output of `show running-config | include ^username`, stored
    by mistake as a whole configuration. 8879 bytes and 337 lines became 136
    and 2, in a commit that was otherwise perfect: right identity, right
    trailers, right tag, intent updated in the same commit.

    Every existing guard passed it, because all of them are about identity,
    emptiness, encoding and commit shape. None asked whether the content is
    plausibly still the same device.

    Fixing the rotation alone would protect the rotation. This lives in
    save_golden(), so the next caller to make the same mistake is refused
    without having to know the mistake exists.
    """

    FULL = (
        "version 17.6\nhostname r1\n!\n"
        "username admin privilege 15 password 0 admin\n!\n"
        "vrf definition MGMT\n address-family ipv4\n!\n"
        "interface GigabitEthernet1\n ip address 203.0.113.1 255.255.255.0\n"
        "interface GigabitEthernet2\n ip address 203.0.113.5 255.255.255.0\n"
        "interface Loopback0\n ip address 203.0.113.9 255.255.255.255\n!\n"
        "router ospf 1\n network 203.0.113.0 0.0.0.255 area 0\n!\n"
        "router bgp 65001\n neighbor 203.0.113.5 remote-as 65002\n!\n"
        "ip access-list extended MGMT-IN\n permit ip any any\n!\n"
        "line con 0\n!\nline vty 0 4\n transport input ssh\n!\nend\n")

    # Exactly what the rotation stored.
    FILTERED = "username admin privilege 15 secret 9 $9$salt$hash\n"

    @pytest.fixture(autouse=True)
    def _no_intent(self, lab, monkeypatch):
        """These devices have no committed intent, so intent explains no
        shrink (C310): the real answer, `unknown`, in place of the lab's
        everything-matches stub, which would explain every one."""
        from modules.nsot import intent_match as im
        self.intent_state = "unknown"
        monkeypatch.setattr(im, "intent_match",
                            lambda repo, list_name, hostname, config_text, platform="": {
                                "state": self.intent_state, "adds": 0, "removes": 0,
                                "reordered": 0, "lines": [], "why": "no committed intent"})

    def test_a_shrink_committed_intent_renders_is_accepted_and_recorded(self, lab):
        """C310: the vty standardisation took r1's `line` sections 5 -> 3, and
        the guard refused the deploy's own capture and then Save All. A
        capture that IS what intent renders explains its own shrink."""
        import subprocess

        self._save(lab, self.FULL)
        smaller = self.FULL.replace("line con 0\n!\n", "")
        self.intent_state = "match"
        out = self._save(lab, smaller)
        assert out["ok"] is True and out["changed"] == ["r1"]
        msg = subprocess.run(["git", "-C", lab, "log", "-1", "--format=%B"],
                             capture_output=True, text=True).stdout
        assert "Structural-Change: r1 line 2->1, which is what committed intent renders" in msg

    def test_one_refused_device_leaves_the_others_recorded(self, lab):
        """C310: one device's refusal was every device's row. Each is judged
        alone: r9 recorded, r1 refused with ITS reason, and no baseline."""
        from modules.nsot.repo import GoldenItem, save_golden

        save_golden("lab", [GoldenItem("r1", self.FULL, "203.0.113.1", platform="cisco_ios"),
                            GoldenItem("r9", self.FULL.replace("hostname r1", "hostname r9"),
                                       "203.0.113.19", platform="cisco_ios")],
                    source="manual", actor="test", allow_new=True)
        nine = self.FULL.replace("hostname r1", "hostname r9").replace(
            "transport input ssh", "transport input ssh telnet")
        out = save_golden("lab", [GoldenItem("r1", self.FILTERED, "203.0.113.1", platform="cisco_ios"),
                                  GoldenItem("r9", nine, "203.0.113.19", platform="cisco_ios")],
                          source="save_all", actor="test", allow_new=False,
                          inventory_size=2)
        assert out["ok"] is True and out["changed"] == ["r9"]
        assert [r["device"] for r in out["refused"]] == ["r1"]
        assert "r1: the capture has fewer structural sections" in out["refused"][0]["reason"]
        assert "r9" not in out["refused"][0]["reason"]
        assert not out.get("baseline")
        assert "transport input ssh telnet" in read_shipped(os.path.join(lab, "golden", "r9.cfg"))
        assert "interface Loopback0" in read_shipped(os.path.join(lab, "golden", "r1.cfg"))

    def test_the_refusal_names_the_screen_not_a_parameter(self, lab):
        self._save(lab, self.FULL)
        out = self._save(lab, self.FILTERED)
        assert "acknowledge_structural_change" not in out["error"]
        assert "acknowledge it with a reason on the capture's preview" in out["error"]

    def _save(self, repo_path, text, **kw):
        """`lab` yields the repo path; the list name resolves through the
        patched get_list_data_dir, so any name reaches the same directory."""
        from modules.nsot.repo import GoldenItem, save_golden
        kw.setdefault("allow_new", True)      # these fixtures onboard
        return save_golden("lab",
                           [GoldenItem("r1", text, "203.0.113.1", platform="cisco_ios")],
                           source="manual", actor="test", **kw)

    def test_a_filtered_capture_is_refused(self, lab):
        assert self._save(lab, self.FULL)["ok"] is True

        out = self._save(lab, self.FILTERED)
        assert out["ok"] is False
        assert "fewer structural sections" in out["error"]
        assert "interface 3->0" in out["error"]

    def test_the_refusal_leaves_the_golden_intact(self, lab):
        self._save(lab, self.FULL)
        path = os.path.join(lab, "golden", "r1.cfg")
        before = read_shipped(path)

        self._save(lab, self.FILTERED)
        assert read_shipped(path) == before

    def test_a_genuine_structural_change_is_accepted_with_acknowledgement(
            self, lab):
        """Decommissioning is real and must stay possible."""
        self._save(lab, self.FULL)
        smaller = self.FULL.replace(
            "interface GigabitEthernet2\n ip address 203.0.113.5 255.255.255.0\n",
            "")

        refused = self._save(lab, smaller)
        assert refused["ok"] is False, "it must not pass silently"

        allowed = self._save(lab, smaller,
                             acknowledge_structural_change=True)
        assert allowed["ok"] is True
        assert allowed["changed"]

    def test_an_ordinary_edit_needs_no_acknowledgement(self, lab):
        """The guard must not make normal saves require a flag."""
        self._save(lab, self.FULL)
        edited = self.FULL.replace("transport input ssh",
                                   "transport input ssh telnet")
        out = self._save(lab, edited)
        assert out["ok"] is True

    def test_growth_is_never_refused(self, lab):
        self._save(lab, self.FULL)
        grown = self.FULL.replace(
            "!\nend\n",
            "interface GigabitEthernet3\n ip address 203.0.113.13 "
            "255.255.255.0\n!\nend\n")
        assert self._save(lab, grown)["ok"] is True

    def test_a_first_save_has_nothing_to_compare_against(self, lab):
        """Onboarding must not need an acknowledgement."""
        assert self._save(lab, self.FULL)["ok"] is True

    def test_fault_injection_truncation_at_the_first_router_block(self, lab):
        """The clab-sync guard's own fault-injection case, applied here.

        A capture cut at the first `router` line keeps every interface and
        still loses the routing processes — the failure a length check or a
        byte-count would wave through.
        """
        self._save(lab, self.FULL)
        truncated = self.FULL[:self.FULL.index("router ospf 1")]

        out = self._save(lab, truncated)
        assert out["ok"] is False
        assert "routing 2->0" in out["error"]

    def test_a_refusal_writes_nothing_for_the_refused_and_leaves_no_dirty_tree(self, lab):
        """Each device is judged alone (C310, which replaced "a refusal writes
        NOTHING, even for earlier devices"). What that rule protected stays:
        nothing is left written and uncommitted. The passing device is in the
        commit, the refused one is untouched, and the tree is clean."""
        import subprocess

        from modules.nsot.repo import GoldenItem, save_golden

        good = self.FULL.replace("hostname r1", "hostname r9")
        assert save_golden("lab",
                           [GoldenItem("r1", self.FULL, "203.0.113.1", platform="cisco_ios"),
                            GoldenItem("r9", good, "203.0.113.9", platform="cisco_ios")],
                           source="manual", actor="test",
                           allow_new=True)["ok"] is True
        r9_before = read_shipped(os.path.join(lab, "golden", "r9.cfg"))

        grown = self.FULL.replace("!\nend\n", "interface GigabitEthernet9\n!\nend\n")
        out = save_golden("lab",
                          [GoldenItem("r1", grown, "203.0.113.1", platform="cisco_ios"),
                           GoldenItem("r9", self.FILTERED, "203.0.113.9", platform="cisco_ios")],
                          source="manual", actor="test", allow_new=True)

        assert out["ok"] is True and out["changed"] == ["r1"]
        assert [r["device"] for r in out["refused"]] == ["r9"]
        assert read_shipped(os.path.join(lab, "golden", "r9.cfg")) == r9_before
        shown = subprocess.run(["git", "-C", lab, "show", "HEAD:golden/r1.cfg"],
                               capture_output=True, text=True).stdout
        assert "interface GigabitEthernet9" in shown
        dirty = subprocess.run(["git", "-C", lab, "status", "--porcelain", "--", "golden"],
                               capture_output=True, text=True).stdout
        assert dirty == ""

    def test_the_guard_counts_every_kind_it_claims_to(self):
        from modules.nsot.repo import section_counts
        counts = section_counts(self.FULL)
        assert counts == {"interface": 3, "routing": 2, "vrf": 1,
                          "line": 2, "acl": 1}

class TestABaselineNeedsNoCommit:
    """A fleet already in sync produced no restore point.

    Save All ran over nine devices, every capture matched its committed
    golden, `save_golden` correctly refused an empty commit — and returned
    before any tagging, so there was no baseline either. The operator learned
    that by reading git.

    "No changes" is not the absence of evidence. It is the strongest evidence
    available for exactly the claim a baseline makes: every device was
    captured and compared and found equal to what this commit records. A fleet
    that had drifted got a baseline; a fleet that was perfect did not.

    The tag goes on the existing HEAD. An empty commit to hang it on would be
    a false record of a change.
    """

    BODY = ("hostname {name}\n!\ninterface GigabitEthernet1\n"
            " ip address 203.0.113.1 255.255.255.0\n!\n"
            "router ospf 1\n!\nline vty 0 4\n!\nend\n")

    def _items(self, names):
        from modules.nsot.repo import GoldenItem
        return [GoldenItem(n, self.BODY.format(name=n), f"203.0.113.{i + 1}", platform="cisco_ios")
                for i, n in enumerate(names)]

    def _head(self, lab):
        from modules.nsot.repo import git
        return git(lab, "rev-parse", "HEAD")[1].strip()

    def _tree(self, lab, ref):
        from modules.nsot.repo import git
        return git(lab, "rev-parse", f"{ref}^{{tree}}")[1].strip()

    def _subject(self, lab, ref):
        from modules.nsot.repo import git
        return git(lab, "log", "-1", "--format=%s", ref)[1].strip()

    def _body(self, lab, ref):
        from modules.nsot.repo import git
        return git(lab, "log", "-1", "--format=%B", ref)[1]

    def _tags(self, lab, pattern="baseline/*"):
        from modules.nsot.repo import git
        return [t for t in git(lab, "tag", "-l", pattern)[1].splitlines() if t]

    def test_an_unchanged_whole_fleet_save_tags_a_baseline_at_head(self, lab):
        from modules.nsot.repo import save_golden

        names = ["r1", "r2", "r3"]
        first = save_golden("lab", self._items(names), source="save_all",
                            actor="user", inventory_size=3, skipped=[],
                            allow_new=True)
        assert first["ok"] and first["commit"]
        head_before = self._head(lab)
        baselines_before = set(self._tags(lab))

        again = save_golden("lab", self._items(names), source="save_all",
                            actor="user", inventory_size=3, skipped=[],
                            allow_new=True)

        assert again["ok"] is True
        # The decision is RECORDED (2026-09-28): one empty commit, its tree the
        # previous HEAD's, its subject saying nothing changed.
        assert again["commit"] and again["decision_only"]
        assert self._tree(lab, again["commit"]) == self._tree(lab, head_before)
        assert "no configuration changed" in self._subject(lab, again["commit"])

        new = set(self._tags(lab)) - baselines_before
        assert len(new) == 1, f"expected one new baseline, got {new}"
        assert again["baseline"] in new
        assert sorted(again["unchanged"]) == names

    def test_that_baseline_points_at_the_existing_head(self, lab):
        from modules.nsot.repo import git, save_golden

        names = ["r1", "r2"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=2, skipped=[], allow_new=True)
        head = self._head(lab)

        out = save_golden("lab", self._items(names), source="save_all",
                          actor="user", inventory_size=2, skipped=[],
                          allow_new=True)
        tagged = git(lab, "rev-parse", f"{out['baseline']}^{{commit}}")[1].strip()
        # On the decision commit, which holds exactly the tree it measured.
        assert tagged == out["commit"]
        assert self._tree(lab, tagged) == self._tree(lab, head)
        assert "Baseline: earned" in self._body(lab, tagged)

    def test_the_annotation_says_it_measured_rather_than_changed(self, lab):
        from modules.nsot.repo import git, save_golden

        names = ["r1", "r2"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=2, skipped=[], allow_new=True)
        out = save_golden("lab", self._items(names), source="save_all",
                          actor="user", inventory_size=2, skipped=[],
                          allow_new=True)

        body = git(lab, "tag", "-n99", "-l", out["baseline"])[1]
        assert "verified equal" in body
        assert "no changes" in body.lower()

    def test_a_skipped_device_yields_neither_commit_nor_baseline(self, lab):
        """A baseline may not be claimed for a fleet one member of which was
        never measured — the whole point of the coverage rule."""
        from modules.nsot.repo import save_golden

        names = ["r1", "r2", "r3"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=3, skipped=[], allow_new=True)
        head_before = self._head(lab)
        before = set(self._tags(lab))

        # No allow_new: these devices are already onboarded, so this is a
        # resolution, and it must succeed as one.
        out = save_golden("lab", self._items(["r1", "r2"]), source="save_all",
                          actor="user", inventory_size=3,
                          skipped=[{"hostname": "r3", "reason": "offline"}])

        assert out["ok"] is True
        assert out.get("baseline", "") == ""
        assert set(self._tags(lab)) == before, "no baseline may appear"
        # The DENIAL is recorded, with its reason, on a commit changing nothing.
        assert out["decision_only"] and "Baseline: denied" in self._body(lab, out["commit"])
        assert "r3" in self._body(lab, out["commit"])
        assert self._tree(lab, out["commit"]) == self._tree(lab, head_before)

    def test_coverage_is_unproven_when_the_caller_says_nothing(self, lab):
        """Callers that do not supply inventory size get no baseline.

        Unproven is the right default: a baseline is a claim, and an unmade
        measurement cannot support one. This also keeps every pre-existing
        caller behaving exactly as before.
        """
        from modules.nsot.repo import save_golden

        names = ["r1", "r2"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=2, skipped=[], allow_new=True)
        before = set(self._tags(lab))

        out = save_golden("lab", self._items(names), source="save_all",
                          actor="user", allow_new=True)
        assert out.get("baseline", "") == ""
        assert set(self._tags(lab)) == before
        assert "Baseline: denied" in self._body(lab, out["commit"]), "the denial is recorded"

    @pytest.mark.parametrize("skipped, earned", [
        ([{"hostname": "r3", "reason": "offline"}], False),
        ([], True),     # the control: the same call over every device earns one
    ])
    def test_a_caller_that_decided_never_earns_one_over_a_skipped_device(self, lab, skipped,
                                                                         earned):
        """C1458: `scripts/nmas-golden-state` passes ``baseline=True`` with the devices it
        could not read as *skipped*, and on the changing path ``baseline=True`` turned the
        coverage check off, so a fleet snapshot could be earned over a device nobody read. A
        save naming a device it could not read never earns one, whoever decided."""
        from modules.nsot.repo import save_golden

        names = ["r1", "r2", "r3"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=3, skipped=[], allow_new=True)
        before = set(self._tags(lab))
        edited = self._items([n for n in names
                              if n not in {s["hostname"] for s in skipped}])
        edited[0].config_text += "ntp server 203.0.113.99\n"

        out = save_golden("lab", edited, source="golden_state", actor="user", baseline=True,
                          inventory_size=3, skipped=skipped)
        assert out["ok"] and out["commit"], out
        body = self._body(lab, out["commit"])
        if earned:
            assert out["baseline"] in set(self._tags(lab)) - before
            assert "Baseline: earned" in body
        else:
            assert out.get("baseline", "") == ""
            assert set(self._tags(lab)) == before, "no fleet snapshot over a skipped device"
            assert ("Baseline: denied: not every inventory device was captured (r3 skipped)"
                    in body), body

    def test_a_changed_save_still_baselines_on_its_own_commit(self, lab):
        """The pre-existing path is untouched."""
        from modules.nsot.repo import save_golden

        names = ["r1", "r2"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=2, skipped=[], allow_new=True)
        edited = self._items(names)
        edited[0].config_text += "ntp server 203.0.113.99\n"

        out = save_golden("lab", edited, source="save_all", actor="user",
                          inventory_size=2, skipped=[], allow_new=True)
        assert out["commit"], "a real change must still commit"
        assert out["baseline"].startswith("baseline/")

    def test_baseline_is_returned_on_both_paths(self, lab):
        """A caller must not have to sift `tags` to learn whether one exists."""
        from modules.nsot.repo import save_golden

        names = ["r1", "r2"]
        committed = save_golden("lab", self._items(names), source="save_all",
                                actor="user", inventory_size=2, skipped=[],
                                allow_new=True)
        unchanged = save_golden("lab", self._items(names), source="save_all",
                                actor="user", inventory_size=2, skipped=[],
                                allow_new=True)

        assert "baseline" in committed and "baseline" in unchanged
        assert committed["baseline"].startswith("baseline/")
        assert unchanged["baseline"].startswith("baseline/")
        assert committed["baseline"] != unchanged["baseline"]

    def test_an_empty_commit_records_a_decision_and_nothing_else(self, lab):
        """Counted, so a future 'just commit something' cannot creep in: one
        empty commit per DECISION, and a save that decides nothing (a
        one-device capture, `baseline=False`) creates none."""
        from modules.nsot.repo import git, save_golden

        names = ["r1", "r2"]
        save_golden("lab", self._items(names), source="save_all", actor="user",
                    inventory_size=2, skipped=[], allow_new=True)
        count = lambda: len(git(lab, "log", "--format=%h")[1].splitlines())  # noqa: E731
        before = count()
        for _ in range(3):
            save_golden("lab", self._items(names), source="save_all",
                        actor="user", inventory_size=2, skipped=[], allow_new=True)
        assert count() == before + 3, "each Save All's decision is recorded"
        save_golden("lab", self._items(["r1"]), source="capture", actor="user",
                    baseline=False, allow_new=True)
        assert count() == before + 3, "no decision, no commit"



def test_a_commit_subject_never_claims_a_baseline(tmp_path, monkeypatch):
    """C83: every golden commit said "golden: baseline N device(s)", tagged
    or not, and 15 of the host's last 20 were not. The subject names what
    happened; only the `baseline/<ts>` tag claims a baseline. Both producers:
    save_golden's own subject and the deploy batch's."""
    import ast
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel in ("modules/nsot/repo.py", "routes/deploy.py"):
        tree = ast.parse(open(os.path.join(root, rel), encoding="utf-8").read())
        literals = [n for n in ast.walk(tree) if isinstance(n, ast.JoinedStr)]
        texts = ["".join(v.value for v in n.values if isinstance(v, ast.Constant)
                         and isinstance(v.value, str)) for n in literals]
        subjects = [t for t in texts if t.startswith("golden: ")]
        assert subjects, f"{rel}: the subject producer was not found (floor)"
        assert not [t for t in subjects if "baseline" in t], (rel, subjects)


class TestANamedPathCommitSaysWhatItCommitted:
    """C238: `changed` and the empty check come from what the commit staged, never from the
    working tree's status, which also lists untracked paths."""

    def test_c238_an_untracked_path_is_neither_changed_nor_a_reason_to_commit(self, lab):
        R.init_repo(lab)
        os.makedirs(os.path.join(lab, "notes"), exist_ok=True)
        os.makedirs(os.path.join(lab, "templates", "stray"), exist_ok=True)
        with open(os.path.join(lab, "templates", "stray", "x.j2"), "w", encoding="utf-8") as fh:
            fh.write("untracked\n")
        with open(os.path.join(lab, "notes", "c238.txt"), "w", encoding="utf-8") as fh:
            fh.write("a: 1\n")
        out = R._commit_paths("Lab", ["notes/c238.txt"], "profile", [], "test")
        assert out["ok"] and out["commit"] and out["changed"] == ["notes/c238.txt"], out
        head = R.git(lab, "rev-parse", "HEAD")[1].strip()
        again = R._commit_paths("Lab", ["notes/c238.txt"], "profile", [], "test")
        assert again == {"ok": True, "commit": "", "changed": [],
                         "message": "No changes to commit."}, again
        assert R.git(lab, "rev-parse", "HEAD")[1].strip() == head
