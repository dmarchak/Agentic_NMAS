"""History (NSOT_GUI_BRIEF 3.4; board D, History as one timeline, signed off 2026-10-03, C369),
on a REAL repository built by the real save path (test_golden_repo's lab), with r2's real
configuration:
- the timeline reads each store ONCE, whatever the number of devices and its filters;
- a commit is one row with its devices (a Save All of two is one row naming both); a row says
  how its person was established; a baseline decision says what it earned, with its tag; a
  commit whose record is known to be wrong is marked, with why;
- filters by device (the fleet's own rows drop out), person, kind (Commits only) and time; a
  cut list says how many it shows of how many; a filter that is not a name is refused, said;
- a commit's change is MASKED (a planted community never leaves);
- the page, its tabs and fragments under the strict policy, with info links; the old Commits
  tab's links open the timeline on commits;
- the client's outcome words for Push now and Verify, executed in duktape.
"""

import os
import re
import types

import pytest

from modules import history_sources as HS
from modules.nsot import repo as R
from tests.registered_networks import register
from tests.test_golden_repo import _seed, lab  # noqa: F401  (the fixture)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R2 = open(os.path.join(ROOT, "tests/fixtures/configs/fleet/r2.cfg"), encoding="utf-8").read()
COMMUNITY = "Zq7PlantedCommunity91"


def _ref(repo):
    return types.SimpleNamespace(name="Lab", repo_dir=repo, data_dir=os.path.dirname(repo),
                                 csv_path=os.path.join(os.path.dirname(repo), "devices.csv"))


@pytest.fixture
def repo(lab):  # noqa: F811
    _seed("Lab", [R.GoldenItem("r2", R2, "203.0.113.12", platform="cisco_ios"),
                  R.GoldenItem("s4", R2.replace("hostname r2", "hostname s4"), "203.0.113.24", platform="cisco_ios")],
          source="save_all", actor="test-person@example.invalid")
    planted = R2.replace("hostname r2\n", f"hostname r2\nsnmp-server community {COMMUNITY} RO\n")
    assert R.save_golden("Lab", [R.GoldenItem("r2", planted, "203.0.113.12", platform="cisco_ios")],
                         source="rotation", actor="other@example.invalid", allow_new=False)["ok"]
    return lab


def _timeline(repo, **kw):
    kw.setdefault("since_days", "")
    return HS.timeline(_ref(repo), **kw)


class TestOneRead:
    def test_each_store_is_read_once_whatever_the_number_of_devices(self, repo, monkeypatch):
        calls = []
        real = R.git

        def counting(r, *args):
            calls.append(args[0])
            return real(r, *args)
        monkeypatch.setattr(R, "git", counting)
        _timeline(repo, members=["r2", "s4"])          # as the page passes the list's devices
        two = list(calls)
        calls.clear()
        _seed("Lab", [R.GoldenItem(f"x{i}", R2.replace("hostname r2", f"hostname x{i}"),
                                   f"203.0.113.{40 + i}", platform="cisco_ios") for i in range(5)],
              source="capture", actor="a@example.invalid")
        calls.clear()
        _timeline(repo, members=["r2", "s4"] + [f"x{i}" for i in range(5)])
        assert calls == two, "seven devices read as two did: one read per source, never per device"
        # golden and intent (each with one read of its renames), measured, commits, decisions.
        assert calls.count("log") == 7, calls

    def test_a_device_view_is_a_fixed_number_of_reads_too(self, repo, monkeypatch):
        calls = []
        real = R.git
        monkeypatch.setattr(R, "git", lambda r, *a: calls.append(a[0]) or real(r, *a))
        _timeline(repo, device="r2")
        # golden and intent each follow the device's file, then read those commits whole.
        assert calls.count("log") <= 8, calls


class TestTheRows:
    def test_newest_first_one_row_per_commit_with_its_devices(self, repo):
        events = _timeline(repo)["events"]
        golden = [e for e in events if e["kind"] == "golden"]
        assert golden[0]["what"] == "Saved config recorded (rotation)" and golden[0]["devices"] == ["r2"]
        save_all = next(e for e in golden if e["what"] == "Saved config recorded (save_all)")
        assert save_all["devices"] == ["r2", "s4"], "a Save all configs of two is ONE row naming both"
        assert save_all["devices_words"] == "r2, s4"

    def test_how_the_person_was_established_is_said(self, repo):
        e = next(e for e in _timeline(repo)["events"] if e["what"] == "Saved config recorded (rotation)")
        _rc, body, _e = R.git(repo, "log", "-1", "--format=%B", e["sha"])
        verified = next((l.split(": ", 1)[1] for l in body.splitlines()
                         if l.startswith("Actor-Verified: ")), "")
        how = HS.VERIFIED_WORDS[verified]
        assert e["who"] == "other@example.invalid" + (f" ({how})" if how else "")
        assert e["who_short"] == "other@example.invalid"

    def test_a_baseline_decision_is_the_fleets_row_with_its_tag(self, repo):
        d = next(e for e in _timeline(repo)["events"] if e["kind"] == "decision")
        assert d["devices"] == [] and d["devices_words"] == "fleet"
        assert d["what"] == "Fleet snapshot earned (save_all)" and d["outcome"] == "earned"
        assert dict(d["record"])["Tag"].startswith("baseline/")

    @pytest.mark.parametrize("decision,state,words", [
        ("denied: 8 device(s) not targeted: ['r1', 'r2']", "not_taken", "not taken: 8 not targeted"),
        ("denied: not every inventory device was captured (s3 skipped)", "denied", "denied: s3 skipped"),
        ("earned", "earned", "earned"),
        ("", "", ""),
    ])
    def test_the_baseline_words_from_the_host_s_real_trailers(self, decision, state, words):
        got = HS.baseline_words(decision, [])
        assert (got["state"], got["words"]) == (state, words)

    def test_a_tag_on_a_commit_that_recorded_nothing_is_not_recorded(self):
        assert HS.baseline_words("", ["baseline/20260901T000000Z"])["state"] == "unrecorded"

    def test_a_known_exception_is_marked_with_why(self, repo, monkeypatch):
        from modules.nsot import record_exceptions
        sha = _timeline(repo)["events"][0]["sha"]
        monkeypatch.setitem(record_exceptions.EXCEPTIONS, sha, {
            "field": "Source", "recorded": "manual", "was": "rotation", "finding": "C104",
            "why": "the rotation's commit said manual"})
        e = next(e for e in _timeline(repo)["events"] if e["sha"] == sha)
        assert "record known wrong" in e["marks"]
        assert e["exception"] == "the rotation's commit said manual"


class TestFilters:
    def test_device_person_kind(self, repo):
        s4 = _timeline(repo, device="s4")["events"]
        assert s4 and all(HS.about(e, "s4") for e in s4), "the fleet's own rows drop out"
        mine = _timeline(repo, person="test-person@example.invalid")["events"]
        assert mine and {e["who_short"] for e in mine} == {"test-person@example.invalid"}
        commits = _timeline(repo, kinds=["commits"])["events"]
        assert commits and {e["kind"] for e in commits} <= {"golden", "intent", "commit"}
        assert "decision" in _timeline(repo)["counts"]

    def test_since_keeps_the_window(self, repo):
        assert _timeline(repo, since_days="7")["events"]
        old = HS.epoch("2000-01-01T00:00:00Z")
        assert all(HS.epoch(e["at"]) > old for e in _timeline(repo, since_days="7")["events"])

    def test_a_cut_list_says_how_many_of_how_many(self, repo):
        got = _timeline(repo, limit=1)
        assert len(got["events"]) == 1 and got["total"] > 1

    def test_an_unreadable_repository_is_said(self, tmp_path):
        """A `.git` git cannot read is said as could not be read; a folder with none is a
        network with no repository yet, said as that state and never as an error (C957)."""
        planted = tmp_path / "planted"
        planted.mkdir()
        (planted / ".git").write_text("gitdir: ../nowhere\n", encoding="utf-8")
        got = HS.timeline(_ref(str(planted)), since_days="")
        assert any("history could not be read" in e for e in got["errors"]) and not got["unborn"]
        none = HS.timeline(_ref(str(tmp_path / "nothing")), since_days="")
        assert none["unborn"] and not [e for e in none["errors"] if "could not be read: " in e
                                       and "git" in e], none["errors"]


class TestTheChangeIsMasked:
    def test_a_planted_community_never_leaves(self, repo):
        sha = next(e["sha"] for e in _timeline(repo)["events"]
                   if e["what"] == "Saved config recorded (rotation)")
        d = HS.diff(repo, sha)
        assert d["ok"] and COMMUNITY not in d["text"] and "snmp-server community" in d["text"]

    def test_a_commit_id_that_is_not_one_is_refused(self, repo):
        assert HS.diff(repo, "--output=/tmp/x")["ok"] is False


@pytest.fixture
def client(repo, monkeypatch, tmp_path):
    import app as A
    from modules.nsot import listref
    register(monkeypatch, tmp_path, "Lab")    # the readers key their values by its id (C1944)
    monkeypatch.setattr(listref, "active", lambda: _ref(repo))
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda *a, **k: [{"hostname": "r2"}, {"hostname": "s4"}])
    return A.app.test_client()


def _quiet(monkeypatch, repo):
    """What drawing History may not do: run a reader (it draws what they hold, C3166) or move
    the repository's head (a read). Answers both, to compare before and after a draw."""
    from modules import reader_job
    ran = []
    monkeypatch.setattr(reader_job, "request_run", lambda *a, **k: ran.append(a))
    return lambda: (list(ran), R.head(repo))


def _rows(html):
    """Each History list row's one-line summary and the detail under it, as text."""
    import html as _h
    import re
    text = lambda s: " ".join(_h.unescape(re.sub(r"<[^>]+>", " ", s)).split())  # noqa: E731
    rows = re.findall(r'<details class="hist-row[^"]*"[^>]*>\s*<summary class="hist-sum">(.*?)'
                      r'</summary>\s*<div class="hist-detail[^"]*"[^>]*>(.*?)</div>\s*</details>', html, re.S)
    return [text(s) for s, _d in rows], [text(d) for _s, d in rows]


class TestThePage:
    def test_the_page_draws_the_rows_under_the_strict_policy(self, client, repo, monkeypatch):
        from modules import csp
        left = _quiet(monkeypatch, repo)
        before = left()
        r = client.get("/v2/history?since=")
        assert left() == before, "drawing History ran a reader or moved the head"
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert 'data-kind="golden"' in html and 'data-kind="decision"' in html
        summaries, details = _rows(html)
        assert any("Saved config recorded (rotation)" in s and " r2 " in f" {s} " for s in summaries)
        assert any("Fleet snapshot earned (save_all)" in s and "fleet" in s for s in summaries)
        assert 'class="nav-item active" href="/v2/history?list=' in html   # the page's (A1)
        assert 'data-manual="history#timeline"' in html and 'data-manual="history"' in html
        assert COMMUNITY not in html

    def test_each_remote_verify_pressed_is_a_row_masked(self, client, repo, monkeypatch):
        """C1075: Verify the remote pressed twice, the first failing and the second passing, is
        two Timeline rows under their own kind, the earlier failure kept beside the later pass,
        its remedy masked on the way out (the next Verify overwrote it)."""
        from modules import redact
        from modules.nsot import remote as NR
        real = redact.redact_text
        monkeypatch.setattr(redact, "redact_text",
                            lambda text, values=None: real(text).replace("hunter2", "<redacted>"))
        monkeypatch.setattr("modules.config.get_list_data_dir",
                            lambda name: os.path.dirname(repo))
        NR.adopt("Lab", ssh_alias="a", owner="o", repo="r")
        monkeypatch.setattr(NR, "check_key_scope", lambda c: {
            "ok": False, "name": "key_scope", "detail": "unauthenticated",
            "fix": "the key hunter2 is not the deploy key."})
        assert client.post("/remote/verify", json={"list": "Lab"}).get_json()["ok"] is False
        monkeypatch.setattr(NR, "check_key_scope", lambda c: {"ok": True, "name": "key_scope"})
        for name in ("check_read", "check_private"):
            monkeypatch.setattr(NR, name, lambda c: {"ok": True, "name": "x"})
        monkeypatch.setattr(NR, "check_right_repository", lambda *a: {"ok": True, "name": "y"})
        assert client.post("/remote/verify", json={"list": "Lab"}).get_json()["ok"] is True
        html = client.get("/v2/history?since=&kind=remote_verifies").get_data(as_text=True)
        summaries, details = _rows(html)
        assert len(summaries) == 2, summaries
        assert sum("Remote verified: every check passed" in s for s in summaries) == 1
        failed = [d for s, d in zip(summaries, details) if "Remote verify failed: key_scope" in s]
        assert len(failed) == 1, summaries
        assert "unauthenticated To fix: the key <redacted> is not the deploy key." in failed[0]
        assert "hunter2" not in html, "masked on the way out"

    def test_every_filter_is_in_the_address(self, client, repo, monkeypatch):
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history?since=&device=s4&kind=commits").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        summaries, _d = _rows(html)
        assert summaries and all("s4" in s for s in summaries)
        assert 'name="kind" value="commits" checked' in html
        assert "Commits (saved config, intent, profile)" in html     # the kind's summary
        assert "kind=commits" in html                         # the refresh keeps the view

    def test_the_old_commits_tab_opens_the_timeline_on_commits(self, client, repo, monkeypatch):
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history?tab=commits&since=").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        assert 'name="kind" value="commits" checked' in html
        summaries, _d = _rows(html)
        assert summaries and not any("Baseline earned" in s for s in summaries)

    def test_a_filter_that_is_not_a_name_is_refused_and_said(self, client, repo, monkeypatch):
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history?since=&device=r2;%20rm%20-rf").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        assert "the device filter &#39;r2; rm -rf&#39; is not a name" in html

    def test_the_timeline_fragment_redraws_alone(self, client, repo, monkeypatch):
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history/timeline?since=&kind=commits").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        assert html.lstrip().startswith('<section class="card hist-timeline"')
        assert "nmas:history from:body" in html and "Saved config recorded" in html

    def test_the_commit_fragment_is_masked(self, client, repo, monkeypatch):
        sha = next(e["sha"] for e in _timeline(repo)["events"]
                   if e["what"] == "Saved config recorded (rotation)")
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get(f"/v2/history/commit/{sha}").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        assert "snmp-server community" in html and COMMUNITY not in html

    def test_the_baselines_tab_draws_the_stored_judgement(self, client, monkeypatch):
        from modules import reader_job
        ran = []
        monkeypatch.setattr(reader_job, "request_run", lambda *a, **k: ran.append(a))
        monkeypatch.setattr(reader_job, "read_cached", lambda name: {"doc": {"last_good": {
            "value_at": "2026-10-02T03:00:00Z", "value": {"lists": {"Lab": {"baselines": [
                {"tag": "baseline/20261001T235242Z", "created": "2026-10-01T23:52:42Z",
                 "decision": "earned", "usable": True, "withdrawn": False, "stale": []},
                {"tag": "baseline/20260927T154517Z", "created": "2026-09-27T15:45:17Z",
                 "decision": "earned", "usable": False, "withdrawn": True,
                 "withdrawn_why": "it records r2 broken by hand", "stale": []},
                {"tag": "baseline/20260920T000000Z", "created": "2026-09-20T00:00:00Z",
                 "decision": "unrecorded", "usable": False, "withdrawn": False,
                 "stale": ["s1"]}]}}}}}})
        html = client.get("/v2/history?tab=baselines").get_data(as_text=True)
        assert 'data-baseline="baseline/20261001T235242Z"' in html
        assert "it records r2 broken by hand" in html and "predates a credential change on s1" in html
        assert ran == [], "the tab ran a reader to draw what it holds"
        assert "not recorded" in html
        # One line per baseline; its reasons open UNDER it (the operator, 2026-10-02: they had
        # squeezed the tag and the action into narrow cells).
        summaries, details = _rows(html)
        assert len(summaries) == 3
        assert all("broken by hand" not in s and "predates" not in s for s in summaries)
        assert "it records r2 broken by hand" in details[1]
        assert "predates a credential change on s1" in details[2]

    def test_the_baselines_tab_draws_each_claim_never_the_stronger(self, client, monkeypatch, repo):
        """Register E7: a baseline without an operational snapshot claims "configured" and is
        drawn as that, saying it does not say the network was working; one that claims
        "configured and working" says so and no more. Today's Baselines panel drew it as a
        badge until it left at 7.8 (2026-10-17, tests/test_golden_state.py held it)."""
        from modules import reader_job
        from modules.nsot import golden_state as gs
        monkeypatch.setattr(reader_job, "read_cached", lambda name: {"doc": {"last_good": {
            "value_at": "2026-10-02T03:00:00Z", "value": {"lists": {"Lab": {"baselines": [
                {"tag": "baseline/20261002T000000Z", "created": "2026-10-02T00:00:00Z",
                 "decision": "earned", "usable": True, "withdrawn": False, "stale": [],
                 "claim": gs.WORKING, "claim_detail": gs.WORKING},
                {"tag": "baseline/20261001T000000Z", "created": "2026-10-01T00:00:00Z",
                 "decision": "earned", "usable": True, "withdrawn": False, "stale": [],
                 "claim": gs.CONFIGURED, "claim_detail": "configuration only"}]}}}}}})
        left = _quiet(monkeypatch, repo)
        before = left()
        _summaries, details = _rows(client.get("/v2/history?tab=baselines").get_data(
            as_text=True))
        assert left() == before, "drawing History ran a reader or moved the head"
        assert f"It claims: {gs.WORKING}." in details[0]
        assert "does not say the network was working" not in details[0]
        assert "It claims: configuration only." in details[1]
        assert "Configuration only: it does not say the network was working" in details[1]

    def test_the_baselines_tab_before_any_read_says_so(self, client, monkeypatch):
        from modules import reader_job
        ran, asked = [], []
        monkeypatch.setattr(reader_job, "request_run", lambda *a, **k: ran.append(a))
        monkeypatch.setattr(reader_job, "read_cached", lambda name: asked.append(name) or {})
        assert "have not been read yet" in client.get("/v2/history?tab=baselines").get_data(
            as_text=True)
        # Not read yet is said from the store, never read by the page itself (C3166).
        assert "baseline-usability" in asked and ran == [], (asked, ran)

    def test_the_authorisations_tab_is_gone_and_its_link_opens_the_timeline(self, client, repo, monkeypatch):
        """C708 (the operator, 2026-10-12: "What is this tab for? If not needed, remove it"). It
        showed only the retired Oxidized freshness gate's authorisations, which nothing has
        written since Phase 3, and the host held none. An old link opens the Timeline."""
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history?tab=authorisations").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        assert "Authorisations" not in re.sub(r"<script.*?</script>", "", html, flags=re.S)
        assert 'id="hist-auth"' not in html and "Oxidized divergence" not in html
        assert "Timeline" in html

    def test_the_remote_header_says_the_sentence(self, client, repo, monkeypatch):
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history/remote").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        # Before the reader's first read (C3166: the header draws the held answer), whether
        # anything is uncommitted is said to be not read yet, never "Everything is committed".
        assert 'id="hist-remote"' in html and "Everything is committed" not in html
        assert "not yet compared with the remote" in html
        assert "Whether anything is uncommitted is not read yet" in html
        assert "remote-push-failed" not in html and "remote-last-verify" not in html

    def test_c328_push_now_and_verify_carry_their_network_and_a_push_naming_none_is_refused(
            self, client, monkeypatch, repo):
        """A write carries its list: the header's Push now and Verify post the network whose
        History drew them, and a push naming none is refused with nothing pushed, never sent to
        whichever network is active (C328)."""
        import time

        from modules.nsot import remote as NR
        from modules.readers import remote_publication as P
        monkeypatch.setattr(P, "status_for", lambda name: {
            "state": "ahead", "ahead": 1, "remote": "a/b", "branch": "main",
            "asked_at": time.time(), "value_at": "2026-10-17T05:00:00Z"})
        html = client.get("/v2/history/remote").get_data(as_text=True)
        urls = re.findall(r'data-url="([^"]*)"', html)
        assert len(urls) == 2 and all("?list=" in u for u in urls), urls
        from routes import remote as RR
        pushed = []
        monkeypatch.setattr(NR, "push", lambda name, actor="": pushed.append(name) or {"ok": True})
        monkeypatch.setattr(RR, "_reread_publication", lambda: None)
        r = client.post("/remote/push", json={})
        assert r.status_code == 400 and pushed == []
        assert "names no network" in r.get_json()["error"]
        assert client.post(urls[1].replace("&amp;", "&"), json={}).status_code == 200
        assert len(pushed) == 1 and pushed[0] == urls[1].split("list=", 1)[1].split("&")[0]

    def test_the_header_draws_the_one_sentence_its_level_and_escapes(self, client, monkeypatch, repo):
        """C223: the one sentence `remote_publication.describe` makes, drawn as made, its level
        the server's, the evidence on hover, every value escaped; a level the header does not
        know is never drawn as in sync. Today's Git tab and Remote card drew it until they left
        at 7.8 (2026-10-17, tests/test_remote_publication.py held them to it)."""
        import time

        from modules.readers import remote_publication as P
        pub = {"state": "ahead", "ahead": 1, "remote": "a/<b>", "branch": "main",
               "head": "7a72258" + "0" * 33, "remote_head": "cf4d96d" + "0" * 33,
               "oldest_sha": "7a72258", "oldest_at": time.time() - 300, "asked_at": time.time(),
               "value_at": "2026-10-17T05:00:00Z"}
        monkeypatch.setattr(P, "status_for", lambda name: pub)
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history/remote").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        words = re.search(r'<p class="hist-remote-words">(.*?)</p>', html, re.S).group(1)
        assert '<span class="badge badge-warn">not pushed</span>' in words, words
        assert "1 commit(s) not pushed to a/&lt;b&gt;" in words and "a/<b>" not in html
        assert "HEAD 7a72258, a/&lt;b&gt; main at cf4d96d" in words, "the evidence, on hover"
        monkeypatch.setattr(P, "describe", lambda pub, now=None, uncommitted=0: {
            "level": "weird", "state": "weird", "clause": "x", "detail": ""})
        words = re.search(r'<p class="hist-remote-words">(.*?)</p>',
                          client.get("/v2/history/remote").get_data(as_text=True), re.S).group(1)
        assert "badge-ok" not in words and "in sync" not in words, words

    def test_the_card_draws_the_last_failed_push_and_verify_from_the_record(
            self, client, monkeypatch, repo):
        """The operator, 2026-10-05: a push's own answer announces `remote`, which redraws this
        card, so "Not pushed: <why>" held only in the browser vanished as it arrived. The card
        draws the last failure and the last Verify from the list's record, so any redraw keeps
        them; what reaches the page is masked."""
        from modules import redact
        from modules.nsot import remote as NR
        # What reaches the page passes through the masking function (its own rules are tested
        # in tests/test_provider_redaction.py and beside it): a planted secret it knows.
        real = redact.redact_text
        monkeypatch.setattr(redact, "redact_text",
                            lambda text, values=None: real(text).replace("hunter2", "<redacted>"))
        monkeypatch.setattr(NR, "load_remote", lambda name: {
            "last_push_failure": {"at": "2026-10-05T18:00:00Z", "by": "a@b",
                                  "reason": "auth failed: password hunter2 refused"},
            "last_verify": {"at": "2026-10-05T18:01:00Z", "by": "c@d", "ok": False,
                            "write_probe": False,
                            "failed": [{"name": "read_works", "detail": "ls-remote failed",
                                        "fix": "the key hunter2 cannot read the repository."}]}})
        left = _quiet(monkeypatch, repo)
        before = left()
        html = client.get("/v2/history/remote").get_data(as_text=True)
        assert left() == before, "drawing History ran a reader or moved the head"
        failed = re.search(r'<p class="hist-remote-said bad" id="remote-push-failed">(.*?)</p>',
                           html, re.S).group(1)
        # Board E2a: who pushed is drawn by display name, the part before the "@".
        assert "Last push failed" in failed and "(a)" in failed and "auth failed" in failed
        assert "a@b" not in html and "c@d" not in html
        assert "hunter2" not in html, "masked on the way out, the remedy too (C1016)"
        verify = re.search(r'id="remote-last-verify">(.*?)</div>', html, re.S).group(1)
        assert "failed:" in verify and "(c)" in verify
        assert re.search(r"<li><code>read_works</code> \(ls-remote failed\)<br>"
                         r"<strong>To fix:</strong> the key <redacted> cannot read", verify.replace(
                             "&lt;", "<").replace("&gt;", ">")), verify


class TestTheClientWords:
    def _outcome(self, kind, status, body):
        import json
        import dukpy
        from tests.payload_render import shipped
        return dukpy.evaljs("var window = {};\n" + shipped("nmas_history.js")
                            + f"\nwindow.NMAS_HISTORY.remoteOutcome({json.dumps(kind)}, {status}, "
                            + json.dumps(body) + ")")

    def test_verify_and_push_words(self):
        ok = self._outcome("verify", 200, {"ok": True, "checks": [{"ok": True}] * 4})
        assert ok == {"ok": True, "words": "Verified: 4 of 4 checks passed"}
        bad = self._outcome("verify", 200, {"ok": False, "checks": [
            {"ok": True, "name": "read_works"}, {"ok": False, "name": "is_private", "detail": "public"}]})
        assert bad["words"] == "Not verified: is_private (public)"
        # Each failed check's own remedy, as the check wrote it (C1016).
        fixed = self._outcome("verify", 200, {"ok": False, "checks": [
            {"ok": False, "name": "is_private", "detail": "public",
             "fix": "it is PUBLIC. Make it private before pushing."}]})
        assert fixed["words"] == ("Not verified: is_private (public). To fix: it is PUBLIC. "
                                  "Make it private before pushing.")
        assert self._outcome("push", 200, {"ok": True}) == {"ok": True, "words": "Pushed"}
        # C328: a tag named and not sent is a partial, never green.
        assert self._outcome("push", 200, {"ok": True, "tags_not_sent": ["baseline/1"]}) == {
            "ok": False, "words": "Pushed the branch; not sent, kept for the next push: baseline/1"}
        assert self._outcome("push", 403, {"error": "a person is required"})["words"] == \
            "Not pushed: a person is required"
        assert self._outcome("push", 500, None)["ok"] is False


def test_a_self_healing_decision_redraws_history():
    """C2851 (its decision half): a decision announced only `drift`, which neither of History's
    timelines hears, so a new decision (a held one included) was not drawn until another key
    fired. A pass's decisions now announce `heal_decisions`, and both timelines (History's page
    and a device's History tab) hear it. Its mark half: a mark announces it too, so a mark made
    in another tab is drawn; its own tab's redraw keeps the press's words, the record drawn to
    its author saying "by you" however it is drawn (`is_viewer`; tests/test_live_marks.py)."""
    import re
    from modules import invalidation as I
    assert "heal_decisions" in I.ANNOUNCERS["heal-decide"]
    assert "heal_decisions" in I.DECLARED["heal_proposal_v2.mark"]
    # C2406: both timelines hear `history`, which the decision's announcement and the mark's
    # route write carry beside `heal_decisions` (`invalidation.with_history`).
    assert "history" in I.with_history(I.ANNOUNCERS["heal-decide"], "heal-decide")
    assert "history" in I.with_history(I.DECLARED["heal_proposal_v2.mark"],
                                       "heal_proposal_v2.mark")
    # History's own card also redraws when the history-newest reader stores the rows it draws
    # as History opens (C3166), which it announces only when they move, and when History's
    # index re-reads the rows any other view draws and they moved (`history_index`); a
    # device's tab when the index re-reads the device's own view and its rows moved.
    for path, want in (("templates/v2/_history_timeline.html",
                        ["history", "history_newest", "history_index"]),
                       ("templates/v2/_history.html", ["history", "history_index"])):
        text = open(path, encoding="utf-8").read()
        heard = re.findall(r"nmas:(\w+) from:body", re.search(r'hx-trigger="([^"]*)"',
                                                                text).group(1))
        assert heard == want, (path, heard)
