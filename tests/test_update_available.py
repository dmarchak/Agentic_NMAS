"""The top bar's quiet "Update available" (the operator, 2026-10-02): an update is news,
not a problem, but it should be noticeable where a person looks, not only on Help > About.

- It is drawn only when origin/main is ahead AND CI passed a commit since the running one
  (the Update operation's target, C436), neutral in colour, and opens the Update page; its
  hover says how many commits it installs and since when.
- It TURNS INTO the Needs attention row: when any of the row's conditions holds (CI failed
  or cancelled, behind past the measured 20 h, the fetch failed, an update asked from this
  commit that did not happen), the indicator is gone and the row is there. One decision,
  `attention.release_level()`, is read by both, so they can never show together and never
  both be absent for an installable update.
"""

import time

import pytest

from modules import attention

RUN, TIP = "a" * 40, "b" * 40


def _iso(seconds_ago):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - seconds_ago))


def _value(**over):
    """The reader's value (C436 shape): its target is the tip exactly when the tip's verdict
    is a pass, unless the case names ``verdicts`` or ``target``."""
    v = {"running": RUN, "tip": TIP, "state": "behind", "behind": 3, "branch": "main",
         "behind_since": _iso(600), "ci": {"tip": TIP, "state": "verified"}}
    v.update(over)
    ci = v.get("ci") or {}
    v.setdefault("verdicts", {ci["tip"]: ci} if ci.get("tip") else {})
    v.setdefault("target", v["tip"] if ci.get("tip") == v["tip"] and ci.get("state") == "verified"
                 else "")
    return v


def _cached(value):
    return {"state": "ok", "doc": {"last_good": {"value": value, "value_at": _iso(30)},
                                   "stale_after_seconds": 750}}


NO_UPDATE_ASKED = {}
FAILED_UPDATE = {"outcome": "rolled_back", "from": RUN, "to": TIP, "requested_by": "op@example.com",
                 "reason": "the new version did not come up"}

#: Every case: the stored comparison, the last update's outcome, and whether the
#: indicator shows. Where it does not, the row's presence is asserted beside it.
CASES = [
    ("installable", _value(), NO_UPDATE_ASKED, True),
    ("ci_still_checking", _value(ci={"tip": TIP, "state": "pending"}), NO_UPDATE_ASKED, False),
    ("ci_never_asked", _value(ci={}), NO_UPDATE_ASKED, False),
    ("ci_for_another_tip", _value(ci={"tip": "c" * 40, "state": "verified"}), NO_UPDATE_ASKED,
     False),
    ("ci_failed", _value(ci={"tip": TIP, "state": "failed"}), NO_UPDATE_ASKED, False),
    ("ci_cancelled", _value(ci={"tip": TIP, "state": "cancelled"}), NO_UPDATE_ASKED, False),
    ("behind_too_long", _value(behind_since=_iso(21 * 3600)), NO_UPDATE_ASKED, False),
    ("fetch_failed", _value(state="behind_unfetched", behind=None, fetch_error="refused"),
     NO_UPDATE_ASKED, False),
    ("update_did_not_happen", _value(), FAILED_UPDATE, False),
    ("at_the_tip", _value(state="at_tip", tip=RUN, behind=0), NO_UPDATE_ASKED, False),
    ("not_on_the_remote", _value(state="not_on_remote", behind=None), NO_UPDATE_ASKED, False),
]


@pytest.fixture
def running(monkeypatch):
    from routes import health
    monkeypatch.setattr(health, "_COMMIT", RUN)


def _last(monkeypatch, last):
    monkeypatch.setattr("modules.update_op.outcome", lambda: {"value": last})


class TestTheDecision:
    @pytest.mark.parametrize("name,value,last,shows", CASES, ids=[c[0] for c in CASES])
    def test_shown_only_for_an_installable_update(self, name, value, last, shows):
        got = attention.update_available(value, last=last)
        assert (got is not None) is shows, (name, got)

    def test_the_hover_says_how_far_behind_and_since_when(self):
        # Judged against a stated clock an hour after the date it prints: on the real clock
        # the 20 h "behind too long" rule hid the pill from 2026-10-03T10:05Z (C353's survey).
        import calendar
        now = calendar.timegm(time.strptime("2026-10-02T15:05:00Z", "%Y-%m-%dT%H:%M:%SZ"))
        got = attention.update_available(_value(behind_since="2026-10-02T14:05:00Z"),
                                         last=NO_UPDATE_ASKED, now=now)
        assert got["title"].startswith("3 commits to install from origin/main (aaaaaaa → bbbbbbb)")
        # C3290: the builder writes the instant; the chip says it in the viewer's zone.
        assert "CI passed" in got["title"] and "since 2026-10-02T14:05:00Z" in got["title"]
        one = attention.update_available(_value(behind=1), last=NO_UPDATE_ASKED)
        assert one["title"].startswith("1 commit to install")

    @pytest.mark.parametrize("name,value,last,shows", CASES, ids=[c[0] for c in CASES])
    def test_it_turns_into_the_row_never_beside_it(self, monkeypatch, running, name, value, last,
                                                    shows):
        """For an update CI passed, exactly one of the two is drawn: the quiet
        indicator, or the Needs attention row. The row's own source computes the
        row, from the same stored value."""
        _last(monkeypatch, last)
        rows = attention.pushed_source(cached=_cached(value))["rows"]
        assert not (shows and rows), (name, rows)
        if name in ("ci_failed", "ci_cancelled", "behind_too_long", "fetch_failed",
                    "update_did_not_happen", "not_on_the_remote"):
            assert rows and rows[0]["level"] in ("warning", "danger"), name


class TestTheTopBar:
    def _get(self, monkeypatch, value, last=NO_UPDATE_ASKED):
        import app as A
        _last(monkeypatch, last)
        monkeypatch.setattr("modules.reader_job.read_cached",
                            lambda name: _cached(value) if name == "app-pushed" else
                            {"state": "absent", "doc": None, "why": "not in this test"})
        return A.app.test_client().get("/v2/update-available")

    def _offerable(self, monkeypatch, gates=None, loops=()):
        """The in-app path's own gates (C2337): the installed updater's, and the SDN loops."""
        from modules import update_op as U
        monkeypatch.setattr(U, "updater_gates", lambda install=None: set(
            U.SAFE_DEPLOY_GATES if gates is None else gates))
        monkeypatch.setattr(U, "sdn_loops_running", lambda: list(loops))

    def test_an_installable_update_is_a_neutral_link_to_the_update_page(self, monkeypatch,
                                                                        running):
        from modules import update_op
        self._offerable(monkeypatch)
        before = update_op.pending()
        r = self._get(monkeypatch, _value())
        body = r.get_data(as_text=True)
        assert update_op.pending() == before, "drawing the pill asked for an update"
        assert r.status_code == 200 and 'class="update-pill"' in body
        assert 'href="/v2/update"' in body and "Update" in body and "available" in body
        assert 'title="3 commits to install from origin/main' in body
        # C3290: its hover and label say since when in the viewer's zone, never the raw
        # instant or Python's "YYYY-MM-DD HH:MM UTC".
        import re
        for attr in ("title", "aria-label"):
            said = re.search(rf'{attr}="([^"]*)"', body).group(1)
            assert re.search(r"ahead since [^;]*\d\d?:\d\d", said), said
            assert not re.search(r"\dT\d\d:\d\d:\d\dZ|\d{4}-\d\d-\d\d \d\d:\d\d UTC", said), said
        assert "warn" not in body and "danger" not in body         # neutral, not a problem
        assert "script-src" in (r.headers.get("Content-Security-Policy") or "")

    @pytest.mark.parametrize("gates,loops,words", [
        ((), (), "the in-app update does not yet run the refusal while an SDN loop runs, the page "
                 "smoke after the restart (rolling back on a failure) (install this release's "
                 "updater, a host step)"),
        (None, ("sdn_lab",), "an SDN loop runs on sdn_lab")])
    def test_held_it_names_the_commit_and_why(self, monkeypatch, running, gates, loops, words):
        """C2337 (the operator, 2026-11-03): until the in-app update runs the safe-deploy
        script's gates, the pill names the commit it would install and is drawn held, saying
        why; it still opens the Update page, whose gates refuse its Confirm."""
        import html as _h

        from modules import update_op
        self._offerable(monkeypatch, gates=gates, loops=loops)
        before = update_op.pending()
        body = _h.unescape(self._get(monkeypatch, _value()).get_data(as_text=True))
        assert update_op.pending() == before, "drawing the pill asked for an update"
        assert 'class="update-pill update-pill-held"' in body and 'href="/v2/update"' in body
        assert f"Update to {TIP[:7]}: not offered: {words}" in body, body[:900]
        assert f" to {TIP[:7]} (held)" in body

    def test_on_a_laptop_kit_it_is_held_saying_a_kit_updates_by_repin(self, monkeypatch,
                                                                      running):
        """A laptop kit is moved only by `kit repin <sha>` (docs/LAB9_LAPTOP_RUN.md): the pill
        is drawn held with that alone, never offering the update, even with every in-app
        gate passing; the safe-deploy script's advice is the host's, not the kit's."""
        import html as _h

        from modules import installation_kind as K
        self._offerable(monkeypatch)
        monkeypatch.setattr(K, "kind", lambda: K.LAPTOP_KIT)
        body = _h.unescape(self._get(monkeypatch, _value()).get_data(as_text=True))
        assert 'class="update-pill update-pill-held"' in body, body[:900]
        assert (f"Update to {TIP[:7]}: not offered: a laptop kit updates by `kit repin <sha>`, "
                "docs/LAB9_LAPTOP_RUN.md\"") in body, body[:900]
        assert "safe-deploy" not in body and f" to {TIP[:7]} (held)" in body
        # Pressed: the pill's link opens the Update page, which says how a kit updates and
        # whose every Update button is disabled.
        import re

        import app as A
        href = re.search(r'<a class="update-pill update-pill-held" href="([^"]+)"', body).group(1)
        page = _h.unescape(A.app.test_client().get(href).get_data(as_text=True))
        assert "a laptop kit updates by `kit repin <sha>`" in page, page[:900]
        posts = re.findall(r'<button[^>]*id="update-confirm"[^>]*hx-post="/update/apply"[^>]*>',
                           page)
        assert posts and all(re.search(r"\sdisabled[\s>]", b) for b in posts), posts
        # And what that button would send, sent anyway, is refused naming the kind.
        sent = re.search(r"hx-vals='(\{[^']*\})'", posts[0]).group(1)
        import json

        from modules import update_op
        before = update_op.pending()
        r = A.app.test_client().post("/update/apply", data=json.loads(sent))
        assert r.status_code == 409, r.get_data(as_text=True)[:600]
        assert "this installation's kind is laptop_kit" in _h.unescape(r.get_data(as_text=True))
        assert update_op.pending() == before, "a kit's refused update left a request behind"

    @pytest.mark.parametrize("value,last", [
        (_value(ci={"tip": TIP, "state": "pending"}), NO_UPDATE_ASKED),
        (_value(ci={"tip": TIP, "state": "failed"}), NO_UPDATE_ASKED),
        (_value(), FAILED_UPDATE),
        (_value(state="at_tip", tip=RUN, behind=0), NO_UPDATE_ASKED)])
    def test_nothing_is_drawn_otherwise(self, monkeypatch, running, value, last):
        from modules import update_op
        before = update_op.pending()
        assert "update-pill" not in self._get(monkeypatch, value, last).get_data(as_text=True)
        assert update_op.pending() == before, "drawing the pill asked for an update"

    def test_a_comparison_for_another_commit_draws_nothing(self, monkeypatch, running):
        from modules import update_op
        before = update_op.pending()
        body = self._get(monkeypatch, _value(running="c" * 40)).get_data(as_text=True)
        assert update_op.pending() == before, "drawing the pill asked for an update"
        assert "update-pill" not in body

    def test_every_page_carries_the_slot_and_it_redraws_when_the_reader_runs(self):
        import app as A
        from modules import update_op
        before = update_op.pending()
        page = A.app.test_client().get("/v2/").get_data(as_text=True)
        assert update_op.pending() == before, "drawing Home asked for an update"
        slot = page[page.index('id="nmas-update"') - 60:page.index('id="nmas-update"') + 200]
        assert 'hx-get="/v2/update-available"' in slot
        assert "nmas:app_version from:body" in slot


class TestTheUpdatePageAsADocument:
    """Stage 5 step 6, slice 1 (the operator's GUI pick of 2026-11-25: C): the Update page says
    its answer and its action before its evidence, the facts, then the Update button with its
    "Not now", then the checks, closed, their line the count of those that pass, then the
    commits, the after-steps and what it does not do, each closed."""

    def test_the_answer_and_action_come_before_the_evidence(self, monkeypatch, running):
        import re

        import app as A
        from routes import v2
        TestTheTopBar._offerable(self, monkeypatch)
        TestTheTopBar._get(self, monkeypatch, _value())
        page = A.app.test_client().get("/v2/update").get_data(as_text=True)
        with A.app.test_request_context("/v2/update"):
            gates = v2._update_ctx()["p"]["gates"]
        passed = sum(1 for g in gates if g["state"] == "pass")
        assert gates and passed < len(gates), gates
        at = {k: page.index(m) for k, m in (("confirm", 'id="update-confirm"'),
                                            ("checks", 'id="update-checks"'),
                                            ("not", 'id="update-not-sec"'))}
        # (This value names no commits, so their section is not drawn.)
        assert 'id="update-commits-sec"' not in page
        assert at["confirm"] < at["checks"] < at["not"], at
        sec = re.search(r'<details class="doc-sec" id="update-checks"[^>]*>\s*<summary>(.*?)'
                        r'</summary>', page, re.S)
        assert sec and " open" not in sec.group(0).split(">")[0], "the checks start closed"
        assert f'title="{passed} of {len(gates)} pass"' in sec.group(1), sec.group(1)
        assert f">{len(gates) - passed} to look at<" in sec.group(1)

    def test_not_now_is_one_line_naming_the_checks_never_their_details(self, monkeypatch,
                                                                         running):
        """Stage 5 step 6: "Not now" ran every failing check's detail together in one
        paragraph above the button; it is one line, how many of the checks don't pass and
        their names, with Checks below saying why (the details stay on its hover)."""
        import re
        from html import unescape

        import app as A
        from modules import words
        from routes import v2
        TestTheTopBar._offerable(self, monkeypatch)
        TestTheTopBar._get(self, monkeypatch, _value())
        page = A.app.test_client().get("/v2/update").get_data(as_text=True)
        with A.app.test_request_context("/v2/update"):
            gates = v2._update_ctx()["p"]["gates"]
        held = [g for g in gates if g["state"] != "pass"]
        assert held, "the value holds the update back"
        line = re.search(r'<p class="muted" id="update-why-not"[^>]*>(.*?)</p>', page, re.S)
        assert line, "the Not now line is drawn"
        said = unescape(line.group(1))
        assert said == (f"Not now: {len(held)} of {len(gates)} checks don't pass "
                        f"({words.series([g['name'] for g in held])}). Checks, below, says why.")
        assert not any(g["detail"] and g["detail"] in said for g in held), said


def _docs_repos(tmp_path, changes):
    """A bare origin and a checkout at c0; origin's c1 changes *changes* (``{path: text}``)."""
    import subprocess

    from tests.test_update_button import _g
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True,
                   capture_output=True)
    (work / "app.py").write_text("0")
    _g(work, "add", "-A")
    _g(work, "commit", "-q", "-m", "c0")
    c0 = _g(work, "rev-parse", "HEAD")
    for path, text in changes.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_text(text)
    _g(work, "add", "-A")
    _g(work, "commit", "-q", "-m", "c1")
    _g(work, "push", "-q", "origin", "HEAD:main")
    _g(work, "reset", "-q", "--hard", c0)
    return work, c0


class TestAnUpdateOfDocumentsAlone:
    """C1112 (the operator, W3, 2026-10-17: "Update available" offered for a documents-only
    commit): an update whose commits change only documents the host never reads is no news
    and never a row for being behind; one that changes the manual (the app serves it) or any
    program is offered as before."""

    @pytest.mark.parametrize("changes, runs", [
        ({"docs/NOTES.md": "x", "docs/fidelity/a.md": "y"}, False),
        ({"docs/NOTES.md": "x", "docs/manual/page.md": "y"}, True),
        ({"docs/THIRD_PARTY.json": "{}"}, True),
        ({"docs/NOTES.md": "x", "modules/a.py": "y"}, True),
    ])
    def test_the_reader_says_whether_the_update_changes_what_the_host_runs(
            self, tmp_path, changes, runs):
        from modules.readers import app_pushed as P
        work, c0 = _docs_repos(tmp_path, changes)
        v = P.judge(str(work), c0)
        out = P.enrich(str(work), v, {}, verdict=lambda r, t: (0, "CI passed"),
                       jobs=lambda run: {"steps": []})
        assert out["target"], out
        assert out["host_runs_changes"] is runs, out

    def test_no_chip_and_no_row_for_being_behind_by_documents_alone(self, monkeypatch):
        last = {}
        docs = _value(host_runs_changes=False)
        assert attention.update_available(docs, last) is None
        long_behind = _value(behind_since=_iso(attention.BEHIND_TOO_LONG_S + 600))
        assert attention.pushed_level(long_behind)[0] == "warning", "floor: behind too long"
        assert attention.pushed_level(dict(long_behind, host_runs_changes=False)) == ("info", "")
        # Unknown (no target, or the difference unread) is offered as before.
        assert attention.update_available(_value(host_runs_changes=None), last) is not None
        assert attention.update_available(_value(host_runs_changes=True), last) is not None

    def test_every_read_of_docs_in_the_product_is_a_served_document(self):
        """`app_pushed.SERVED_DOCS` names every part of docs/ the product reads: each
        ``os.path.join(..., "docs", <name>, ...)`` in modules/ and routes/, parsed."""
        import ast

        from modules.readers import app_pushed as P
        from tests import source_index
        reads = []
        for path in source_index.tracked("modules", "routes", suffix=".py"):
            with open(path, encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "join"):
                    continue
                parts = [a.value for a in node.args if isinstance(a, ast.Constant)
                         and isinstance(a.value, str)]
                if "docs" in parts and parts.index("docs") + 1 < len(parts):
                    reads.append("docs/" + parts[parts.index("docs") + 1])
        assert len(reads) >= 2, f"floor: the manual and its third-party list ({reads})"
        assert all(P.runs_on_host(r) or P.runs_on_host(r + "/") for r in reads), reads
        assert not P.runs_on_host("docs/OPEN_FINDINGS.md")
