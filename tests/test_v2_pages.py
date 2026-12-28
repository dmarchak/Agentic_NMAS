"""The redesign's landing page (Needs attention) and Help > About, on option A
(approved 2026-09-30), and the `app-pushed` reader behind About's "Pushed"
line and its Needs attention row.

The reader runs against REAL repositories (a bare origin and a clone), so
`git ls-remote`, `cat-file`, `merge-base` and `rev-list` answer as they do on
the host. The landing draws rows built by the real `attention.row()`.
"""

import html as html_mod
import json
import os
import re
import subprocess

import pytest

from modules import attention

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _client():
    import app as A
    return A.app.test_client()


def _text(html):
    return html_mod.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))


# ------------------------------------------------------------------ the reader

def _git(cwd, *args):
    out = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                         env=dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                                  GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com"))
    return out.stdout.strip()


@pytest.fixture
def repos(tmp_path):
    """A bare origin with three commits on main, and a clone at the first."""
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True,
                   capture_output=True)
    shas = []
    for i in range(3):
        (work / "f").write_text(str(i))
        _git(work, "add", "f")
        _git(work, "commit", "-q", "-m", f"c{i}")
        shas.append(_git(work, "rev-parse", "HEAD"))
    _git(work, "push", "-q", "origin", "HEAD:main")
    return {"origin": origin, "work": work, "shas": shas}


class TestTheAppPushedReader:
    def test_at_the_tip(self, repos):
        from modules.readers import app_pushed as P

        v = P.judge(str(repos["work"]), repos["shas"][2])
        assert v["state"] == "at_tip" and v["behind"] == 0
        assert "was the tip of origin/main when last asked" in P.words(v)

    def test_behind_is_counted_when_the_tip_is_here(self, repos):
        from modules.readers import app_pushed as P

        v = P.judge(str(repos["work"]), repos["shas"][0])
        assert v["state"] == "behind" and v["behind"] == 2
        assert P.words(v).startswith("when last asked, the host ran 2 commits behind what was pushed")

    def test_a_tip_this_checkout_has_not_fetched_is_said_never_counted(self, repos, tmp_path):
        from modules.readers import app_pushed as P

        other = tmp_path / "other"
        subprocess.run(["git", "clone", "-q", str(repos["origin"]), str(other)], check=True,
                       capture_output=True)
        (other / "f").write_text("new")
        _git(other, "commit", "-qam", "c3")
        _git(other, "push", "-q", "origin", "HEAD:main")
        v = P.judge(str(repos["work"]), repos["shas"][2])
        assert v["state"] == "behind_unfetched" and v["behind"] is None
        assert "had not fetched" in P.words(v) and "unknown until it is fetched" in P.words(v)

    def test_a_local_commit_is_not_on_the_remote(self, repos):
        from modules.readers import app_pushed as P

        (repos["work"] / "f").write_text("local")
        _git(repos["work"], "commit", "-qam", "local only")
        local = _git(repos["work"], "rev-parse", "HEAD")
        v = P.judge(str(repos["work"]), local)
        assert v["state"] == "not_on_remote" and "was not on origin/main" in P.words(v)

    def test_a_remote_that_cannot_be_asked_raises_never_up_to_date(self, repos):
        from modules.readers import app_pushed as P

        _git(repos["work"], "remote", "set-url", "origin", str(repos["origin"]) + "-missing")
        with pytest.raises(RuntimeError, match="answered nothing"):
            P.judge(str(repos["work"]), repos["shas"][2])

    def test_the_reader_is_declared_and_announces_every_run(self):
        """Every completed check refreshes open pages, changed or not (the
        operator, 2026-10-01: "asked 7 min ago" from a reader asking every
        300 s, because an unchanged answer was not announced)."""
        from modules import invalidation, reader_job
        from modules.readers import app_pushed as P

        assert "modules.readers.app_pushed" in reader_job.DECLARED_MODULES
        assert P.READER.invalidates == ("app_version",) and "app_version" in invalidation.VOCABULARY
        assert P.READER.announce_if is None and P.READER.name not in reader_job.CHANGE_ONLY


# ---------------------------------------------------- the Needs attention row

def _cached(value, at="2026-09-30T10:00:00Z"):
    return {"state": "ok", "doc": {"last_good": {"value": value, "value_at": at},
                                   "stale_after_seconds": 750}}


class TestThePushedRow:
    def _source(self, value, running="a" * 40, monkeypatch=None):
        from routes import health
        monkeypatch.setattr(health, "_COMMIT", running)
        return attention.pushed_source(cached=_cached(value))

    def test_quiet_at_the_tip(self, monkeypatch):
        r = self._source({"running": "a" * 40, "tip": "a" * 40, "state": "at_tip", "behind": 0},
                         monkeypatch=monkeypatch)
        assert r["rows"] == [] and "was the tip of origin/main when last asked" in r["checked"]

    def test_an_update_available_is_not_a_row(self, monkeypatch):
        """A release being available is true and not wrong (the operator,
        2026-10-02): no row; the source's finding says it, and About and the
        Update page offer it."""
        import time
        value = {"running": "a" * 40, "tip": "b" * 40, "state": "behind", "behind": 2,
                 "branch": "main", "behind_since": time.strftime(
                     "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 600))}
        r = self._source(value, monkeypatch=monkeypatch)
        assert r["rows"] == []
        assert r["checked"].startswith("when last asked, the host ran 2 commits behind")

    @pytest.mark.parametrize("extra,why", [
        ({"ci": {"tip": "b" * 40, "state": "failed"}}, "CI failed for bbbbbbb"),
        ({"ci": {"tip": "b" * 40, "state": "cancelled"}}, "CI cancelled for bbbbbbb"),
        ({"behind_since": "2026-09-01T00:00:00Z"}, "the host has run behind for "),
        ({"state": "behind_unfetched", "behind": None, "fetch_error": "connection refused"},
         "the new release could not be fetched: connection refused")])
    def test_a_warning_only_for_something_actually_wrong(self, monkeypatch, extra, why):
        value = {"running": "a" * 40, "tip": "b" * 40, "state": "behind", "behind": 2,
                 "branch": "main", **extra}
        (row,) = self._source(value, monkeypatch=monkeypatch)["rows"]
        assert row["level"] == "warning" and row["cause"].startswith(why[0].upper() + why[1:])

    def test_ci_passing_or_still_checking_and_a_recent_release_make_no_row(self, monkeypatch):
        for ci in ({"tip": "b" * 40, "state": "verified"}, {"tip": "b" * 40, "state": "pending"},
                   {"tip": "c" * 40, "state": "failed"}):        # another commit's failure
            assert self._source({"running": "a" * 40, "tip": "b" * 40, "state": "behind",
                                 "behind": 1, "ci": ci}, monkeypatch=monkeypatch)["rows"] == [], ci

    def test_not_on_the_remote_names_no_deploy(self, monkeypatch):
        r = self._source({"running": "a" * 40, "tip": "b" * 40, "state": "not_on_remote",
                          "behind": None}, monkeypatch=monkeypatch)
        (row,) = r["rows"]
        assert row["action"]["known"] is False and "command" not in row["action"]

    def test_a_comparison_for_another_commit_is_not_this_commits(self, monkeypatch):
        r = self._source({"running": "c" * 40, "tip": "b" * 40, "state": "behind", "behind": 5},
                         monkeypatch=monkeypatch)
        assert r["rows"] == [] and "not compared yet" in r["checked"]

    def test_nothing_stored_is_a_source_that_could_not_be_read(self):
        r = attention.pushed_source(cached={"state": "absent", "doc": None,
                                            "why": "no reader has written it"})
        assert r["state"] == "unreadable" and "not compared yet" in r["rows"][0]["cause"]

    def test_it_is_one_of_the_landings_sources(self):
        assert attention.pushed_source in attention.SOURCES

    def test_a_failed_ci_run_names_the_update_page_as_its_remedy(self, monkeypatch):
        # The Update page, never a terminal command (the operator, 2026-09-30):
        # it waits for CI itself when CI is still checking.
        # Premise corrected (C3425, the operator, 2026-11-13): the row is a WARNING ("critical
        # = a network outage"), and Update is its remedy only when a newer release CI passed
        # exists ("not "Update…" when no newer release exists"), so the app-pushed reader's
        # value here offers one; tests/test_ci_runs_disagree.py holds the other actions.
        from routes import health
        monkeypatch.setattr(health, "_COMMIT", "a" * 40)
        newer = {"running": "a" * 40, "state": "behind", "tip": "b" * 40, "target": "b" * 40,
                 "verdicts": {"b" * 40: {"state": "verified"}}}
        r = attention.ci_source(cached=_cached({"commit": "a" * 40, "state": "failed",
                                                "sentence": "run 9 failed: 2 tests"}),
                                pushed=_cached(newer))
        (row,) = r["rows"]
        assert row["level"] == "warning" and row["action"]["open"] == "app_update"
        assert "command" not in row["action"]


# ------------------------------------------------------------- the landing

def _page(rows, sources=None, unreadable=()):
    return {"ok": True, "headline": "", "rows": rows, "unreadable": list(unreadable),
            "badge": attention.badge_of(rows, []),     # the page's own count (needs_attention)
            "sources": sources or [{"source": "reachability", "label": "Reachability", "state": "read",
                                    "read_at": "2026-09-30T10:00:00Z",
                                    "value_at": "2026-09-30T10:00:00Z", "took_ms": 3,
                                    "checked": "9 devices probed", "count": len(rows)}]}


@pytest.fixture
def landing(monkeypatch):
    state = {"page": _page([])}
    monkeypatch.setattr("modules.attention.needs_attention", lambda sources=None: state["page"])
    monkeypatch.setattr("modules.nsot.receipts.read",
                        lambda list_name, device="", limit=50: {"state": "absent", "rows": []})
    return state


class TestTheLanding:
    def test_nothing_wrong_is_one_positive_line_and_the_evidence_one_level_down(self, landing, monkeypatch):
        asked = _comparisons_asked(monkeypatch)
        r = _client().get("/v2/")
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        html = r.get_data(as_text=True)
        assert r.status_code == 200
        text = _text(html)
        assert "Nothing needs attention" in text and "none reports anything a person must do" in text
        # What was checked left Home for Settings › System health (the UX fork's step 5a,
        # C4452): one level down is that page, the line linking to it with the sources' count.
        assert 'data-mercury-line="0"' in html and 'href="/v2/system-health?list=' in html
        assert "1 source checked" in text and "9 devices probed" not in text
        page = _client().get("/v2/system-health").get_data(as_text=True)
        assert "9 devices probed" in _text(page)

    def test_a_row_draws_its_level_cause_devices_and_one_action(self, landing, monkeypatch):
        landing["page"] = _page([attention.row(
            source="reachability", kind="not-answering", key="s3", level="danger",
            what="s3 is not answering",
            cause="Three probes in a row missed it.", devices=["s3"], since=1790000000,
            action={"label": "Check the device's console", "command": "nmas-host clab -- uptime"})])
        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/").get_data(as_text=True)
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        text = _text(html)
        assert "Critical" in text and "s3 is not answering" in text and "Three probes" in text
        # s3 is in no network's inventory: its button opens it in the page's (W2's A1).
        assert 'href="/v2/device/s3?list=Default"' in html and "Open s3" in text
        assert 'x-data="copy" data-label="Copy" data-copy="nmas-host clab -- uptime"' in html
        assert 'class="att att-danger"' in html

    def test_an_action_with_no_known_remedy_is_drawn_as_such(self, landing, monkeypatch):
        landing["page"] = _page([attention.row(
            source="drift", kind="unreachable", key="k", level="unknown", what="W", cause="C",
            action={"label": "Check the device answers", "known": False})])
        asked = _comparisons_asked(monkeypatch)
        assert 'class="att-label muted"' in _client().get("/v2/").get_data(as_text=True)
        assert asked == [], "the page ran a reader or compared the commit as it drew"

    def test_a_source_that_could_not_be_read_is_named(self, landing, monkeypatch):
        landing["page"] = _page([], unreadable=["Grafana's alerts"])
        asked = _comparisons_asked(monkeypatch)
        assert "1 could not be read: Grafana's alerts" in _text(_client().get("/v2/").get_data(as_text=True))
        assert asked == [], "the page ran a reader or compared the commit as it drew"

    def test_a_secret_a_row_quotes_is_masked(self, landing, monkeypatch):
        landing["page"] = _page([attention.row(
            source="job_health", kind="job", key="k", level="warning", what="a job failed",
            cause="its output: snmp-server community Pl4ntedC0mmunity RO",
            action={"label": "read it"})])
        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/").get_data(as_text=True)
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        assert "Pl4ntedC0mmunity" not in html and "snmp-server community" in html

    def test_the_list_refetches_on_every_reader_it_draws_from(self, landing):
        """C3166: a reader's announcement reaches Needs attention's background store, which
        recomputes the sources it moves and announces `attention`, which the list hears: each
        reader's key marks a source, and the list listens for the store, never the reader."""
        from modules import attention, attention_store
        html = _client().get("/v2/attention").get_data(as_text=True)
        assert "nmas:attention from:body" in html
        for key in ("job_health", "alerts", "integration_health", "ci_verdict",
                    "app_version", "reachability", "netbox", "remote", "baselines", "drift"):
            assert f"nmas:{key} from:body" not in html, key
            assert attention_store._touched([key]) & set(attention.SOURCE_KEYS), key

    def test_recent_changes_come_from_the_receipts_and_an_unreadable_record_is_said(self, landing,
                                                                                    monkeypatch):
        monkeypatch.setattr("modules.nsot.receipts.read", lambda list_name, device="", limit=50: {
            "state": "ok", "rows": [{"device": "r6", "action": "deploy", "outcome": "deployed",
                                     "at": "2026-09-30T04:10:00Z", "actor": "operator@example.com",
                                     "program_lines": 4}]})
        asked = _comparisons_asked(monkeypatch)
        text = _text(_client().get("/v2/").get_data(as_text=True))
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        # Board E2a: who deployed, by display name (the part before the "@").
        # Premise corrected (the UX fork's step 5c, board recent-changes): the outcome is a
        # coloured label before the change's words, never a word after them.
        assert "deployed Deploy r6 · 4 lines" in text and "by operator " in text
        assert "operator@example.com" not in text
        monkeypatch.setattr("modules.nsot.receipts.read", lambda list_name, device="", limit=50: {
            "state": "unreadable", "rows": []})
        assert "could not be read. This is not the same as no changes" in \
            _text(_client().get("/v2/").get_data(as_text=True))

    def test_the_sidebar_leads_to_the_landing_and_help(self, landing, monkeypatch):
        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/").get_data(as_text=True)
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        assert re.search(r'class="nav-item active" href="/v2/\?list=Default" aria-current="page"',
                         html)
        # Help opens the manual (2026-10-02); About is a page within it.
        assert 'href="/v2/help/getting-started"' in html


#: The sidebar, top to bottom: NSOT_STAGE7_PLAN.md acceptance criterion 10 (signed off
#: 2026-09-30), as the operator has moved it since: Topology joined OBSERVE (P.11), DHCP moved
#: to SOURCE OF TRUTH after NetBox (C529, 2026-10-06), Show commands joined OBSERVE, Intent leads
#: SOURCE OF TRUTH (board FC's FC2, C2283, 2026-11-02), TROUBLESHOOTING above OBSERVE with
#: Incidents and Self-healing (board T, approved provisionally by the operator 2026-11-13;
#: its suggested Problems, Drills and Reports have no page and are not drawn). "—" is the rule
#: above Help and Settings at the bottom.
# Troubleshooting › Fixes beside Incidents (a61bb071, C3849; board fixes-list, approved by the
# operator 2026-11-16). Self-healing left it (the operator, 2026-11-28: "the 'Self-healing'
# page on the sidebar just opens a page in settings, making it redundant. Remove it from the
# sidebar"): its policy is the network's tab in Settings.
# Premise corrected on the fork (C4452, docs/UX_FORK.md; the operator, 2026-12-03, "Approve
# all"): the sidebar is the destinations named for the jobs people do, no section headings, the
# pages a destination holds drawn beneath it only while it is the active one (`SUB_SIDEBAR`).
SIDEBAR = ("Home", "Devices", "Map", "Incidents", "Monitoring", "Configuration", "Activity",
           "Services", "—", "Help", "Settings")

#: The pages each destination holds, drawn beneath it on one of its pages, in order.
SUB_SIDEBAR = {
    "/v2/devices": ("All devices", "Run commands"),
    # The fork's step 9c (board self-healing): Incidents › Self-healing, one control panel
    # whose Fixes tab is the Fixes page, in Fixes' place.
    "/v2/incidents": ("Incidents", "Self-healing"),
    # The fork's step 10a (board monitoring-overview): Monitoring's first page opens on its
    # Overview, every one of its tabs current there.
    "/v2/monitoring": ("Monitoring", "Explore", "Logs"),
    "/v2/intent": ("Intent", "Templates", "Fleet snapshots"),
    "/v2/dhcp": ("DHCP", "SDN"),
    "/v2/settings": ("General", "Credentials", "NetBox", "System health"),
}

_SIDEBAR_PART = re.compile(r'<div class="nav-head">([^<]+)</div>'
                           r'|class="nav-item[^"]*"[^>]*>.*?<span[^>]*>([^<]+)</span>'
                           r'|(<div class="nav-rule">)', re.S)


class TestTheSidebar:
    """P7-07, criterion 10: the sidebar's ORDER is pinned, not only its labels (the manual's
    test reads the labels as a set), and it says nothing beyond its items and headings: the
    footer note "Other items open today's screens" (C746) stood on every page after no item
    opened one, and nothing would have caught it coming back."""

    def _nav(self):
        html = _client().get("/v2/").get_data(as_text=True)
        nav = html.split('<nav class="sidebar" aria-label="Main"', 1)[1].split("</nav>", 1)[0]
        return nav.split(">", 1)[1]                    # the rest of its own opening tag

    def test_its_items_and_headings_in_order(self, landing, monkeypatch):
        asked = _comparisons_asked(monkeypatch)
        got = tuple(m.group(1) or m.group(2) or "—" for m in _SIDEBAR_PART.finditer(self._nav()))
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        assert got == SIDEBAR

    def test_it_says_nothing_but_its_items_and_headings(self, landing, monkeypatch):
        asked = _comparisons_asked(monkeypatch)
        nav = self._nav()
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        nav = re.sub(r'<div class="brand">.*?</div>\s*</div>', "", nav, count=1, flags=re.S)
        nav = re.sub(r'<span id="attention-count".*?</span>', "", nav, count=1, flags=re.S)
        # Board T's items carry no chip and no row of tabs: Needs attention's count is the one
        # (the operator, 2026-11-14: "Remove the "N open" chip from Incidents in the sidebar.
        # Needs attention is the one inbox and its badge the one count"; "no Self-healing chip
        # in the sidebar at all; the sidebar is navigation only"; "remove the "Open · Closed"
        # sub-links under Incidents in the sidebar; they duplicate the Incidents page's tabs").
        assert "tab=open" not in nav and "tab=closed" not in nav, "the page's tabs, not the nav's"
        assert "hx-get" not in nav, "the sidebar reads nothing but Needs attention's count"
        # Premise corrected (board T, 2026-11-14): what the chips and the tabs row said holds
        # elsewhere: the mode in the top bar's one chip slot, and Incidents' two tabs, exactly
        # Open and Closed, on its own page.
        page = _client().get("/v2/").get_data(as_text=True)
        top = page.split('<nav class="sidebar"', 1)[1].split('</nav>', 1)[1]
        assert top.count('id="nmas-heal-auto"') == 1 and "/v2/incidents/heal-auto" in top
        inc = _client().get("/v2/incidents").get_data(as_text=True)
        tabs = re.findall(r'<a class="tab[^"]*"[^>]*data-tab="([a-z]+)">([A-Za-z]+) ·', inc)
        assert tabs == [("open", "Open"), ("closed", "Closed")], tabs
        words = _text(nav).split()
        assert words == " ".join(s for s in SIDEBAR if s != "—").split(), words


def _comparisons_asked(monkeypatch):
    """A list recording every live comparison of the running commit with what was pushed (the
    app-pushed reader's own read and judgement, and a run asked of it): About and its card draw
    the reader's stored answer, and only Check again asks for a new one (C3166)."""
    from modules import reader_job
    from modules.readers import app_pushed
    asked = []
    monkeypatch.setattr(app_pushed, "read", lambda *a, **k: asked.append("read") or {})
    monkeypatch.setattr(app_pushed, "judge", lambda *a, **k: asked.append("judge") or {})
    monkeypatch.setattr(reader_job, "request_run",
                        lambda *a, **k: asked.append(("run", a)) or {})
    return asked


class TestHelpAbout:
    def test_about_draws_each_fact_from_its_one_source(self, monkeypatch):
        from routes import health

        monkeypatch.setattr(health, "_COMMIT", "a" * 40)
        monkeypatch.setattr(health, "version_facts", lambda: {
            "running": "a" * 40, "started_at": "2026-09-30T09:41:00.000Z",
            "version": {"state": "ok", "detail": "running aaaaaaaaaa, the checkout's commit"},
            "ci": {"state": "verified", "sentence": "run 412 passed", "value_at": "2026-09-30T09:50:00Z"}})
        monkeypatch.setattr("modules.reader_job.read_cached", lambda name: _cached(
            {"running": "a" * 40, "tip": "b" * 40, "state": "behind", "behind": 2}))
        asked = _comparisons_asked(monkeypatch)
        text = _text(_client().get("/v2/help/about").get_data(as_text=True))
        assert asked == [], "About compared the commit with what was pushed itself"
        assert "aaaaaaaaaa" in text and "run 412 passed" in text
        assert "when last asked, the host ran 2 commits behind what was pushed" in text
        assert "Check again" in text               # always offered (the operator, 2026-09-30)
        assert "the checkout's commit" in text and "Who you are" in text
        assert "the top bar carries no commit" in text

    def test_the_top_bar_carries_no_commit(self, landing, monkeypatch):
        from routes import health

        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/").get_data(as_text=True)
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        top = html.split('<header class="topbar">')[1].split("</header>")[0]
        assert (health._COMMIT or "zzzz")[:7] not in top

    def test_the_installation_card_refetches_on_its_readers(self, monkeypatch):
        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/help/installation").get_data(as_text=True)
        assert asked == [], "the card compared the commit with what was pushed itself"
        for key in ("ci_verdict", "app_version", "job_health"):
            assert f"nmas:{key} from:body" in html

    def test_about_draws_the_one_composition(self):
        """`/health/version`, its JSON form for today's status bar, left with the bar at 7.8
        (2026-10-15); About draws `version_facts()` itself."""
        from routes import health
        src = open(os.path.join(ROOT, "routes", "v2.py"), encoding="utf-8").read()
        assert "health.version_facts()" in src
        assert health.version_facts()["running"] == health._COMMIT

    @pytest.mark.parametrize("version, ci, said", [
        # Today's status bar's version item's cases (7.2 step 17), on their v2 home since it
        # left at 7.8 (2026-10-15): a mixed version is red and named, a failed or not-judged
        # verdict says so, a verdict that could not be read is not drawn as one.
        ({"state": "mixed_version", "detail": "MIXED: checkout at abc, service running def"},
         {"state": "verified", "sentence": "run 412 passed"},
         ('<span class="badge badge-danger">MIXED VERSION</span>', "service running def")),
        ({"state": "ok", "detail": "the checkout's commit"},
         {"state": "failed", "sentence": "run 413 failed"},
         ('<span class="badge badge-danger">failed</span>', "run 413 failed")),
        ({"state": "ok", "detail": "the checkout's commit"},
         {"state": "not_judged", "sentence": "this commit is not judged yet"},
         ('<span class="badge badge-muted">', "this commit is not judged yet")),
        ({"state": "unknown", "detail": "job health stored no running-version row"},
         {"state": "unknown", "sentence": "not judged yet: never read"},
         ("job health stored no running-version row", "not judged yet: never read")),
    ])
    def test_about_draws_each_version_state(self, monkeypatch, version, ci, said):
        from routes import health

        monkeypatch.setattr(health, "version_facts", lambda: {
            "running": "a" * 40, "started_at": "2026-09-30T09:41:00.000Z",
            "version": version, "ci": dict(ci, value_at="2026-09-30T09:50:00Z")})
        asked = _comparisons_asked(monkeypatch)
        html = _client().get("/v2/help/about").get_data(as_text=True)
        assert asked == [], "About compared the commit with what was pushed itself"
        for words in said:
            assert words in html, (words, version, ci)
        if version["state"] != "mixed_version":
            assert "MIXED VERSION" not in html


class TestThePolicy:
    @pytest.mark.parametrize("url", ["/v2/", "/v2/attention", "/v2/help/about", "/v2/help/installation"])
    def test_strict_and_no_inline_script_or_style(self, url, landing, monkeypatch):
        from modules import csp

        asked = _comparisons_asked(monkeypatch)
        r = _client().get(url)
        assert asked == [], "the page ran a reader or compared the commit as it drew"
        html = r.get_data(as_text=True)
        assert r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html)
        assert not re.search(r"\sstyle=", html) and not re.search(r"\son[a-z]+=", html)


# ------------------------------------------------------------- the toast rule

TOAST_CALL = re.compile(r"\b(?:show)?[Tt]oast\w*\s*\(")


def _v2_population():
    """Every v2 template, and every script the v2 frame loads (read from
    base.html's own tags, so a script added there is scanned)."""
    tdir = os.path.join(ROOT, "templates", "v2")
    files = {os.path.join(tdir, n) for n in os.listdir(tdir) if n.endswith(".html")}
    base = open(os.path.join(tdir, "base.html"), encoding="utf-8").read()
    for rel in re.findall(r"filename='(js/[^']+\.js)'", base):
        if "/vendor/" not in rel:
            files.add(os.path.join(ROOT, "static", rel))
    return sorted(files)


class TestTheToastRule:
    """The operator, 2026-09-30 (NSOT_GUI_BRIEF section 6): a toast only
    ANNOUNCES a result the person might miss and links to one that stays; it
    never holds a result, never duplicates one drawn in place, and a failure
    is never toast-only (C84). The v2 screens make no toast call at all, so
    the first one must arrive with this rule in view."""

    def test_no_v2_screen_holds_a_result_in_a_toast(self):
        files = _v2_population()
        assert sum(f.endswith(".js") for f in files) >= 4      # the frame's own scripts
        assert sum(f.endswith(".html") for f in files) >= 8
        found = [f"{os.path.relpath(f, ROOT)}: {m.group(0)}" for f in files
                 for m in TOAST_CALL.finditer(open(f, encoding="utf-8").read())]
        assert found == []

    def test_the_scan_finds_a_toast(self):
        """The control: today's pages' own call, and a planted one, are found."""
        assert TOAST_CALL.search("showToast('Saved', 'success');")
        assert TOAST_CALL.search("NMAS.toast (msg)")
        assert not TOAST_CALL.search("the toast rule, written in a comment")


class TestTheFailurePageHasV2sLook:
    """C1306 (the operator's walk, 2026-10-18): "Couldn't load: Page not found" drew in the
    browser's serif. The page loaded nmas-v2.css, whose type and colours apply to `body.v2`,
    and its body carried no class; nor did it load the theme, so a dark-mode viewer got it
    light. A navigation's failure is a v2 page: `body.v2`, the theme script, the strict
    policy, the words."""

    def _get(self):
        import app as A
        return A.app.test_client().get(
            "/no-such-page-c1306", headers={"Accept": "text/html,application/xhtml+xml"})

    def test_a_browser_s_404_is_drawn_in_v2_s_look(self):
        r = self._get()
        body = r.get_data(as_text=True)
        assert r.status_code == 404
        assert re.search(r'<body class="v2"', body), body[:400]
        assert "nmas-v2.css" in body and "js/nmas_theme.js" in body, body[:400]
        assert "Couldn&#x27;t load: Page not found" in body or "Couldn't load: Page not found" in body
        from modules.csp import STRICT_POLICY
        assert r.headers.get("Content-Security-Policy") == STRICT_POLICY

    def test_an_htmx_part_still_gets_the_notice_alone(self):
        import app as A
        r = A.app.test_client().get("/no-such-page-c1306", headers={
            "Accept": "text/html", "HX-Request": "true"})
        body = r.get_data(as_text=True)
        assert r.status_code == 404 and "<body" not in body and "notice-danger" in body
