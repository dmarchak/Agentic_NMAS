"""C223: whether a list's history is ON its remote, measured by asking the
remote for its branch, never taken from the push hook's own record.

The operator's R10 demo, 2026-09-29: abandon's commit `7a72258` stayed on the
host while GitHub held `cf4d96d`, and the Git tab read "Everything is
committed". Every state is driven here against real git repositories (a bare
repository as the remote, reached through the list repository's own
`origin`), and the one sentence is executed where the screens draw it.
"""

import json
import os
import subprocess
import time

import pytest

from modules.readers import remote_publication as P


def _g(repo, *args):
    out = subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.com",
                          "-c", "user.name=T", *args], capture_output=True, text=True)
    assert out.returncode == 0, (args, out.stderr)
    return out.stdout.strip()


def _commit(repo, name, when=None):
    with open(os.path.join(repo, name), "w") as fh:
        fh.write(name + "\n")
    _g(repo, "add", name)
    env = dict(os.environ)
    if when:
        env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"] = f"@{int(when)} +0000"
    subprocess.run(["git", "-C", repo, "-c", "user.email=t@example.com", "-c", "user.name=T",
                    "commit", "-q", "-m", f"{name} commit"], check=True, env=env)
    return _g(repo, "rev-parse", "HEAD")


@pytest.fixture
def lab(tmp_path):
    """A list directory with a config repository, and a bare remote as origin."""
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    list_dir = tmp_path / "lists" / "default"
    repo = list_dir / "config_repo"
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    _g(str(repo), "remote", "add", "origin", str(bare))
    (list_dir / "remote.json").write_text(json.dumps(
        {"owner": "acct", "repo": "nsot", "ssh_alias": "a", "branch": "main"}))
    return {"repo": str(repo), "dir": str(list_dir), "bare": str(bare), "tmp": tmp_path}


def _push(lab):
    _g(lab["repo"], "push", "-q", "origin", "HEAD:refs/heads/main")


class TestEachStateFromRealRepositories:
    def test_in_sync(self, lab):
        _commit(lab["repo"], "a")
        _push(lab)
        out = P.judge(lab["repo"], lab["dir"])
        assert out["state"] == "in_sync" and out["ahead"] == 0
        assert out["remote"] == "acct/nsot" and out["head"] == out["remote_head"]

    def test_the_operators_case_one_commit_not_pushed(self, lab):
        """cf4d96d pushed (onboarding), 7a72258 not (abandon)."""
        _commit(lab["repo"], "onboarding")
        _push(lab)
        when = time.time() - 12 * 60
        abandon = _commit(lab["repo"], "abandon", when=when)
        out = P.judge(lab["repo"], lab["dir"])
        assert (out["state"], out["ahead"], out["oldest_sha"]) == ("ahead", 1, abandon)
        assert abs(out["oldest_at"] - int(when)) < 2
        said = P.describe(out, now=int(when) + 12 * 60)
        # Twelve minutes is past UNPUSHED_DANGER_S (2026-10-01): not lag, red.
        assert said["level"] == "danger"
        assert said["clause"] == (f"1 commit(s) not pushed to acct/nsot (oldest: {abandon[:7]}, "
                                  "12 min): auto-push has not sent it, and a commit pushes "
                                  "within seconds")

    def test_the_next_pushed_commit_sends_both(self, lab):
        """The operator's acceptance: after the fix, the next commit's push
        (or Push now) sends the unpushed one with it."""
        _commit(lab["repo"], "onboarding")
        _push(lab)
        _commit(lab["repo"], "abandon")
        _commit(lab["repo"], "next")
        assert P.judge(lab["repo"], lab["dir"])["ahead"] == 2
        _push(lab)
        assert P.judge(lab["repo"], lab["dir"])["state"] == "in_sync"

    def test_c1076_a_recorded_push_failure_is_read_and_a_hold_s_acknowledgement_kept(self, lab):
        """C1076: judge reads the recorded push failure from remote.json, so a commit whose push
        already failed is not drawn as being pushed; and a hold's acknowledgement is read
        whether or not a push ever failed."""
        _commit(lab["repo"], "a")
        _push(lab)
        _commit(lab["repo"], "b", when=time.time() - 2)
        path = os.path.join(lab["dir"], "remote.json")
        cfg = json.loads(open(path).read())
        cfg["auto_push_held"] = {"at": "2026-12-01T10:00:00Z", "reason": "grown"}
        cfg["acknowledged_secrets"] = {"at": "2026-12-01T11:00:00Z"}
        open(path, "w").write(json.dumps(cfg))
        out = P.judge(lab["repo"], lab["dir"])
        assert "push_failed_at" not in out and out["acknowledged_since_hold"] is True
        cfg["last_push_failure"] = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        open(path, "w").write(json.dumps(cfg))
        out = P.judge(lab["repo"], lab["dir"])
        assert out["push_failed_at"] == cfg["last_push_failure"]["at"]
        del cfg["auto_push_held"]
        open(path, "w").write(json.dumps(cfg))
        out = P.judge(lab["repo"], lab["dir"])
        assert P.describe(out)["state"] == "ahead", "a failed push is not one in progress"

    def test_the_oldest_is_the_first_unpushed_not_the_newest(self, lab):
        _commit(lab["repo"], "a")
        _push(lab)
        first = _commit(lab["repo"], "b", when=time.time() - 3600)
        _commit(lab["repo"], "c")
        out = P.judge(lab["repo"], lab["dir"])
        assert out["ahead"] == 2 and out["oldest_sha"] == first

    def test_the_remote_holds_a_commit_this_repository_lacks(self, lab):
        _commit(lab["repo"], "a")
        _push(lab)
        other = str(lab["tmp"] / "other")
        subprocess.run(["git", "clone", "-q", lab["bare"], other], check=True)
        _commit(other, "elsewhere")
        _g(other, "push", "-q", "origin", "HEAD:refs/heads/main")
        out = P.judge(lab["repo"], lab["dir"])
        assert out["state"] == "remote_ahead" and "never force-pushes" in out["reason"]
        assert P.describe(out)["level"] == "danger"

    def test_diverged(self, lab):
        _commit(lab["repo"], "a")
        _push(lab)
        other = str(lab["tmp"] / "other")
        subprocess.run(["git", "clone", "-q", lab["bare"], other], check=True)
        _commit(other, "theirs")
        _g(other, "push", "-q", "origin", "HEAD:refs/heads/main")
        _g(lab["repo"], "fetch", "-q", "origin")          # their commit is known here
        _commit(lab["repo"], "ours")
        assert P.judge(lab["repo"], lab["dir"])["state"] == "diverged"

    def test_a_remote_with_no_branch_counts_every_commit(self, lab):
        _commit(lab["repo"], "a")
        _commit(lab["repo"], "b")
        out = P.judge(lab["repo"], lab["dir"])
        assert (out["state"], out["ahead"]) == ("no_branch", 2)

    def test_a_remote_that_cannot_be_asked_is_not_asked_never_in_sync(self, lab):
        _commit(lab["repo"], "a")
        _g(lab["repo"], "remote", "set-url", "origin", str(lab["tmp"] / "absent.git"))
        out = P.judge(lab["repo"], lab["dir"])
        assert out["state"] == "not_asked" and "ls-remote failed" in out["reason"]
        assert not out.get("unanswered"), "an error the remote answered with stays a row"
        assert P.describe(out)["clause"].startswith("whether it is pushed is unknown")

    def test_a_remote_that_does_not_answer_in_time_is_not_asked(self, lab, monkeypatch):
        _commit(lab["repo"], "a")
        real = P._git

        def slow(repo, *args, timeout=P.LOCAL_GIT_TIMEOUT_S):
            if args and args[0] == "ls-remote":
                assert timeout == P.LS_REMOTE_TIMEOUT_S, "the bound is the measured one"
                raise subprocess.TimeoutExpired(["git"], timeout)
            return real(repo, *args, timeout=timeout)
        monkeypatch.setattr(P, "_git", slow)
        out = P.judge(lab["repo"], lab["dir"])
        assert out["state"] == "not_asked" and f"within {P.LS_REMOTE_TIMEOUT_S} s" in out["reason"]
        assert out["unanswered"] is True, "no answer at all: C2241's line, never a row"

    def test_an_unreadable_record_still_compares_through_origin_and_says_so(self, lab):
        _commit(lab["repo"], "a")
        _push(lab)
        _commit(lab["repo"], "b")
        with open(os.path.join(lab["dir"], "remote.json"), "w") as fh:
            fh.write("{not json")
        out = P.judge(lab["repo"], lab["dir"])
        assert (out["state"], out["ahead"], out["record"]) == ("ahead", 1, "unreadable")
        said = P.describe(out)
        assert said["level"] == "danger" and ("cannot be read, so the push hook refuses every "
                                              "push until it is repaired") in said["clause"]

    def test_no_origin_and_no_record_is_no_remote(self, lab):
        _commit(lab["repo"], "a")
        _g(lab["repo"], "remote", "remove", "origin")
        os.remove(os.path.join(lab["dir"], "remote.json"))
        out = P.judge(lab["repo"], lab["dir"])
        assert out["state"] == "no_remote"
        assert P.describe(out)["clause"] == "no remote: the history is on this host only"

    def test_the_read_covers_every_list_with_a_repository(self, lab, monkeypatch):
        monkeypatch.setattr("modules.config.LISTS_DIR", str(lab["tmp"] / "lists"))
        _commit(lab["repo"], "a")
        out = P.read(lists={"Default": "default", "Empty": "empty"})
        assert set(out["lists"]) == {"default"}, "a list with no repository is not read; keyed by its id (C1944)"

    def test_c4552_a_network_is_found_where_the_accessor_places_it(self, lab, monkeypatch):
        """C4552: the reader joined LISTS_DIR with the registry's slug, a second derivation of
        a network's folder, so a network the accessor (`config.list_data_path`) places
        elsewhere had no repository here. It reads the folder where the accessor says."""
        monkeypatch.setattr("modules.config.LISTS_DIR", str(lab["tmp"] / "elsewhere"))
        monkeypatch.setattr("modules.config.list_data_path",
                            lambda name: lab["dir"] if name == "Default" else "/nonexistent")
        _commit(lab["repo"], "a")
        out = P.read(lists={"Default": "default"})
        assert set(out["lists"]) == {"default"}, out


class TestTheSentence:
    def test_in_sync_reads_as_pushed(self):
        said = P.describe({"state": "in_sync", "remote": "acct/nsot", "branch": "main",
                           "head": "a" * 40, "remote_head": "a" * 40, "asked_at": 100},
                          now=130)
        assert said == {"level": "success", "state": "in_sync",
                        "clause": "and pushed to acct/nsot",
                        "detail": "HEAD aaaaaaa, acct/nsot main at aaaaaaa; compared 30 s ago"}

    def test_c1076_a_commit_auto_push_is_sending_reads_as_being_pushed_then_not_pushed(self):
        """C1076 (the operator's W2 question 1): every commit flashed "1 commit(s) not pushed"
        for the 2 to 6 s its push takes (the reader's commit wake runs before the push hook).
        Younger than PUSHING_S it reads as being pushed, no warning and no Push now; at the
        bound, or once its push is recorded as failed, it is not pushed, as before; Needs
        attention draws no row while it is being pushed."""
        from modules.attention import remote_source

        now = 10_000.0
        base = {"state": "ahead", "ahead": 1, "oldest_sha": "abcdef0", "remote": "acct/nsot",
                "head": "h", "remote_head": "r", "branch": "main"}
        sending = P.describe(dict(base, oldest_at=now - 2), now=now)
        assert (sending["state"], sending["level"]) == ("pushing", "info"), sending
        assert sending["clause"].startswith("1 commit(s) being pushed to acct/nsot by auto-push")
        bound = P.describe(dict(base, oldest_at=now - P.PUSHING_S), now=now)
        assert (bound["state"], bound["level"]) == ("ahead", "warning")
        failed = P.describe(dict(base, oldest_at=now - 2,
                                 push_failed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                              time.gmtime(now - 1))), now=now)
        assert failed["state"] == "ahead", "a push that failed is not one in progress"
        earlier = P.describe(dict(base, oldest_at=now - 2,
                                  push_failed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                               time.gmtime(now - 600))), now=now)
        assert earlier["state"] == "pushing", "an earlier commit's failure is not this one's"
        cached = {"state": "ok", "doc": {"last_good": {"value": {"lists": {"Default": dict(
            base, oldest_at=time.time() - 1, record="ok")}}, "value_at": "2026-09-29T21:10:00Z"},
            "stale_after_seconds": 300}}
        assert remote_source(cached=cached)["rows"] == []

    def test_nothing_read_yet_is_said_and_is_not_green(self):
        said = P.describe({})
        assert said["level"] == "secondary" and "not yet compared" in said["clause"]


class TestNeedsAttention:
    def _cached(self, lists):
        return {"state": "ok", "doc": {"last_good": {"value": {"lists": lists},
                                                     "value_at": "2026-09-29T21:10:00Z"},
                                       "stale_after_seconds": 300}}

    def test_an_unpushed_commit_is_a_row_naming_the_count_and_the_action(self):
        from modules.attention import remote_source

        out = remote_source(cached=self._cached({"Default": {
            "state": "ahead", "ahead": 1, "remote": "acct/nsot", "branch": "main",
            "head": "7a72258" + "0" * 33, "remote_head": "cf4d96d" + "0" * 33,
            "oldest_sha": "7a72258" + "0" * 33, "oldest_at": time.time() - 300,
            "oldest_subject": "abandon: R10 - onboarding withdrawn", "asked_at": time.time(),
            "record": "ok"}}))
        (r,) = out["rows"]
        assert r["what"] == "1 commit(s) on Default not pushed to acct/nsot"
        assert "oldest: 7a72258" in r["cause"] and "Push now" in r["action"]["label"]
        # The button is History's header's; the first text sent the operator to the Git tab,
        # which had no Push (2026-09-29), and the next to today's Remote card, which left at
        # 7.8 (2026-10-17).
        assert "History's header" in r["action"]["label"]
        assert r["action"]["href"] == "/v2/history?list=Default"
        assert r["level"] == "warning" and r["since"]

    def test_a_value_keyed_by_id_or_stored_by_name_is_read_under_either(self, monkeypatch,
                                                                       tmp_path):
        """C1944: the reader keys its value by the network's id. History's header
        (`status_for`) finds it asked by the display name or the id, a value stored before
        (keyed by the display name; expand, then contract) is read the same way, and Needs
        attention names the network by its display name either way."""
        from modules.attention import remote_source
        from tests.registered_networks import register

        register(monkeypatch, tmp_path, "Lab")
        pub = {"state": "ahead", "ahead": 1, "remote": "acct/nsot", "record": "ok",
               "oldest_sha": "7a72258", "oldest_at": time.time() - 60}
        for lists in ({"lab": pub}, {"Lab": pub}):
            cached = self._cached(lists)
            for asked in ("Lab", "lab"):
                assert P.status_for(asked, cached=cached)["ahead"] == 1, (lists, asked)
            (r,) = remote_source(cached=cached)["rows"]
            assert r["what"] == "1 commit(s) on Lab not pushed to acct/nsot", lists
            assert r["action"]["href"] == "/v2/history?list=Lab", lists
        assert P.status_for("Nowhere", cached=self._cached({"lab": pub})) == {}

    #: Each state a row is drawn for, as the reader stores it.
    ROWS = {
        "held": {"state": "ahead", "ahead": 2, "remote": "acct/nsot", "record": "ok",
                 "held": {"since": "2026-10-01T01:11:00Z", "reason": "more snmp_community"}},
        "held, acknowledged since": {"state": "ahead", "ahead": 2, "remote": "acct/nsot",
                                     "record": "ok", "acknowledged_since_hold": True,
                                     "held": {"since": "2026-10-01T01:11:00Z", "reason": "r"}},
        "tags not pushed": {"state": "in_sync", "ahead": 0, "remote": "acct/nsot",
                            "record": "ok", "tags_not_pushed": ["baseline/1"]},
        "ahead": {"state": "ahead", "ahead": 1, "remote": "acct/nsot", "record": "ok",
                  "oldest_sha": "7a72258", "oldest_at": time.time() - 60},
        "record unreadable": {"state": "in_sync", "ahead": 0, "record": "unreadable",
                              "record_detail": "unreadable: x"},
        "diverged": {"state": "diverged", "remote": "acct/nsot", "record": "ok"},
        "not known": {"state": "unreachable", "remote": "acct/nsot", "record": "ok"},
    }

    @pytest.mark.parametrize("case", sorted(ROWS))
    def test_every_action_is_on_v2_never_today_s_pages(self, case):
        """Needs attention is a v2 screen, so its actions name v2's places (no v1/v2 mixing in
        instructions): History's header for Push now and Verify, History › Remote set-up… for
        reading what a push publishes, acknowledging it and connecting; a row whose act is
        History's links there, for the row's own network."""
        from modules.attention import remote_source

        (r,) = remote_source(cached=self._cached({"Default": self.ROWS[case]}))["rows"]
        label = r["action"]["label"]
        for v1 in ("Remote card", "Devices tab", "device list", "Git tab"):
            assert v1 not in label, (case, label)
        if r["action"].get("href") is not None or "History" in label:
            assert r["action"].get("href") == "/v2/history?list=Default", (case, r["action"])
        assert "History" in label or "by hand on the host" in label, (case, label)

    def test_a_remote_that_did_not_answer_is_a_line_and_an_error_it_answered_a_row(self):
        """C2241: a remote is optional, so one that did not answer at all (the reader's
        `unanswered`, its ls-remote timing out) is a line under What was checked, never a
        row; an error the remote answered with is still the row it was."""
        from modules import attention as A

        reason = f"the remote did not answer within {P.LS_REMOTE_TIMEOUT_S} s"
        out = A.remote_source(cached=self._cached({"Default": {
            "state": "not_asked", "unanswered": True, "reason": reason, "remote": "acct/nsot",
            "record": "ok"}}))
        assert out["rows"] == []
        (line,) = [x for x in A._checked_lines([out]) if x["state"] == A.WAITING]
        assert line["checked"] == f"not asked: {reason}"
        out = A.remote_source(cached=self._cached({"Default": {
            "state": "not_asked", "reason": "git ls-remote failed: Permission denied",
            "remote": "acct/nsot", "record": "ok"}}))
        (r,) = out["rows"]
        assert r["level"] == "warning" and "is not known" in r["what"]

    def test_published_lists_are_counted_not_rows(self):
        from modules.attention import remote_source

        out = remote_source(cached=self._cached({"Default": {"state": "in_sync", "ahead": 0,
                                                              "record": "ok"}}))
        assert out["rows"] == [] and "published: Default" in out["checked"]

    def test_in_sync_with_an_unreadable_record_is_a_danger_row(self):
        from modules.attention import remote_source

        out = remote_source(cached=self._cached({"Default": {
            "state": "in_sync", "ahead": 0, "record": "unreadable",
            "record_detail": "unreadable: Expecting property name"}}))
        (r,) = out["rows"]
        assert r["level"] == "danger" and "next commit will not be pushed" in r["what"]

    def test_a_reader_that_never_stored_a_value_is_a_row_not_silence(self):
        from modules.attention import remote_source

        out = remote_source(cached={"state": "absent", "why": "no store yet", "doc": None})
        assert out.get("error") or out.get("rows"), out


class TestAManualPushReReads:
    """Push now goes around the post-commit hooks, so the row it answers stayed
    up for a reader cycle after the push (2026-09-29)."""

    def test_the_push_route_re_reads(self):
        import ast
        import inspect

        import routes.remote as RR

        tree = ast.parse(inspect.getsource(RR.push))
        called = {n.func.id for n in ast.walk(tree)
                  if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        assert "_reread_publication" in called

    def test_the_re_read_runs_the_reader_off_the_request(self, monkeypatch):
        import threading

        import routes.remote as RR

        ran = threading.Event()
        monkeypatch.setattr(P, "refresh_hook", lambda ctx: ran.set())
        RR._reread_publication()
        assert ran.wait(5), "the push did not re-read the remote"


class TestAHeldPushIsSaidAndItsTagsFollow:
    """The operator, 2026-10-01: four commits sat on the host for four hours.
    Every one was HELD at the publication gate (r6's golden had gained an SNMP
    community), the reason was in the log alone, and the row said "not
    pushed" with Push now as its action, which could not work until a person
    re-acknowledged. And the baseline tagged while held would not have been
    sent by the next automatic push, which sent only its own save's tags.
    Driven through the REAL push hook against real repositories."""

    @pytest.fixture
    def hooked(self, lab, monkeypatch):
        from modules.nsot import remote as R
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: lab["dir"] if name == "default" else "/nonexistent")
        cfg = json.loads(open(os.path.join(lab["dir"], "remote.json")).read())
        cfg["auto_push"] = True
        R.save_remote("default", cfg)
        lab["decision"] = {"push": False, "held": True, "needs": "re-acknowledgement",
                           "reason": "what would be published has grown since it was "
                                     "acknowledged: more snmp_community"}
        monkeypatch.setattr(R, "auto_push_decision", lambda *a, **k: lab["decision"])
        return lab

    def _hook(self, lab, tags=()):
        from modules.nsot import archive
        return archive.push_hook({"repo": lab["repo"], "list_name": "default",
                                  "tags": list(tags), "devices": ["r6"]})

    def _remote_tags(self, lab):
        return {l.split("refs/tags/")[1] for l in
                _g(lab["repo"], "ls-remote", "--tags", "origin").splitlines()
                if not l.endswith("^{}")}

    def test_the_hold_is_recorded_drawn_red_and_its_action_is_to_acknowledge(self, hooked):
        from modules import attention
        _commit(hooked["repo"], "profile")
        _push(hooked)
        _commit(hooked["repo"], "r6", when=time.time() - 60)
        out = self._hook(hooked, tags=[])
        assert out["held"] is True
        pub = P.judge(hooked["repo"], hooked["dir"])
        assert "more snmp_community" in pub["held"]["reason"]
        said = P.describe(pub)
        assert said["level"] == "danger" and said["state"] == "held"
        assert "auto-push is HELD" in said["clause"] and "more snmp_community" in said["clause"]
        assert "acknowledges publication" in said["clause"]
        cached = {"state": "ok", "doc": {"last_good": {"value": {"lists": {"Default": pub}},
                                                        "value_at": time.time()}}}
        (row,) = attention.remote_source(cached=cached)["rows"]
        assert row["level"] == "danger" and "held back" in row["what"]
        assert "acknowledge it, then Push now" in row["action"]["label"]

    def test_acknowledged_since_the_hold_says_push_now(self, hooked):
        from modules.nsot import remote as R
        _commit(hooked["repo"], "a")
        _push(hooked)
        _commit(hooked["repo"], "b")
        self._hook(hooked)
        cfg = R.load_remote("default")
        cfg["acknowledged_secrets"] = {"at": "2999-01-01T00:00:00Z"}
        R.save_remote("default", cfg)
        said = P.describe(P.judge(hooked["repo"], hooked["dir"]))
        assert "acknowledged since, so Push now sends them" in said["clause"]

    def test_a_tag_made_while_held_goes_with_the_next_automatic_push(self, hooked):
        from modules.nsot import remote as R
        _commit(hooked["repo"], "a")
        _push(hooked)
        _commit(hooked["repo"], "save-all")
        _g(hooked["repo"], "tag", "-a", "baseline/20261001T050133Z", "-m", "b")
        self._hook(hooked, tags=["baseline/20261001T050133Z"])          # held
        assert "baseline/20261001T050133Z" not in self._remote_tags(hooked)
        assert P.judge(hooked["repo"], hooked["dir"])["tags_not_pushed"] == \
            ["baseline/20261001T050133Z"]
        # Controls: a tag outside the tool's namespaces, and one naming a
        # commit this push does not publish, never ride along.
        _g(hooked["repo"], "tag", "-a", "manual/x", "-m", "m")
        _g(hooked["repo"], "checkout", "-q", "-b", "side")
        _commit(hooked["repo"], "side")
        _g(hooked["repo"], "tag", "-a", "golden/r9/off-branch", "-m", "o")
        _g(hooked["repo"], "checkout", "-q", "main")
        hooked["decision"] = {"push": True, "reason": "acknowledgement still covers this"}
        _commit(hooked["repo"], "next")
        out = self._hook(hooked, tags=[])                                # the NEXT commit
        assert out["ok"] is True and "baseline/20261001T050133Z" in out["tags_pushed"]
        there = self._remote_tags(hooked)
        assert "baseline/20261001T050133Z" in there
        assert "manual/x" not in there and "golden/r9/off-branch" not in there
        assert "auto_push_held" not in R.load_remote("default"), "a push clears the hold"
        assert P.describe(P.judge(hooked["repo"], hooked["dir"]))["state"] == "in_sync"

    def test_in_step_with_a_tag_left_on_the_host_is_not_published(self, hooked):
        _commit(hooked["repo"], "a")
        _g(hooked["repo"], "tag", "-a", "baseline/1", "-m", "b")
        _push(hooked)
        said = P.describe(P.judge(hooked["repo"], hooked["dir"]))
        assert said["state"] == "tags_not_pushed" and said["level"] == "warning"
        assert "1 tag(s) not on it (baseline/1)" in said["clause"]

    def test_an_unpushed_commit_with_no_hold_is_red_once_it_is_not_lag(self):
        base = {"state": "ahead", "ahead": 1, "oldest_sha": "abcdef0", "remote": "acct/nsot",
                "head": "h", "remote_head": "r", "branch": "main"}
        now = 10_000.0
        fresh = P.describe(dict(base, oldest_at=now - 60), now=now)
        late = P.describe(dict(base, oldest_at=now - P.UNPUSHED_DANGER_S), now=now)
        assert fresh["level"] == "warning" and "has not sent it" not in fresh["clause"]
        assert late["level"] == "danger" and "auto-push has not sent it" in late["clause"]


# Today's Git tab's status line, its Remote card's publication line and its list of each
# acknowledged secret left at 7.8 (2026-10-17, P7-21), and their renderer tests with them.
# History's header draws the one sentence (tests/test_history_v2.py,
# `test_the_header_draws_the_one_sentence_its_level_and_escapes`), and History › Remote
# set-up… lists each acknowledged secret by fingerprint (tests/test_remote_setup_v2.py,
# `test_the_card_lists_each_acknowledged_secret_by_fingerprint`).
