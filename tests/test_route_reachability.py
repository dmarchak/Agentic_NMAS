"""Stage 7.0 (1): every route is reachable from a page, non-GUI by design
with a named consumer, or allowlisted with a reason. Exactly one each.

`test_blueprint_reachability.py` asks whether a BLUEPRINT has one route the
page reaches, so an unreachable route inside a reachable blueprint is
invisible to it: `/templatize/rolled-back/<host>/retry`, the only way out of
a state the GUI can put a device into, passed that check for as long as the
editor fetched `/templatize/committed/`. This asks per route, and per METHOD
where one path carries both a read and a write (`tests/route_references.py`
says how a reference and its method are read, and what it cannot see).

Measured 2026-09-27: 212 routes, 218 (method, route) pairs, 59 unreached.
Five are non-GUI with a consumer that references them; the other 54 are the
allowlist, each with its group from NSOT_STAGE7_GUI.md section 1.2 and the
home NSOT_STAGE7_PLAN.md section 6 gives it:

* (a) a feature with no entry point: the serious ones;
* (b) credential management;
* (c) state that exists and is never shown;
* (d) superseded, duplicate or dead: removed in 7.8, or never had a caller.

Measured 2026-10-15: the allowlist is EMPTY. 7.8 removed its last sixteen, and every
route is now reached by a page or non-GUI with a named consumer.

**The allowlist only shrinks.** It is compared with the unreachable set
EXACTLY, in both directions (a new unreachable route fails, and so does an
entry that has become reachable), and its size is pinned by `CEILING`, so
adding an entry is an edit that visibly raises a number.
"""

import os

import pytest

from tests.route_references import ROOT, reachability

#: Reached by something other than a page, BY DESIGN. Each names a file that
#: references the route, and a test checks it does, so the reason cannot go
#: stale unnoticed. ``None`` only where no file can: a browser requests
#: `/favicon.ico` by convention, and that is the reason.
NON_GUI = {
    "GET /clab/sync_targets": ("lab/clab-sync/clab-targets",
                               "the clab host's sync asks for its map; it "
                               "refuses rather than guessing when it cannot"),
    "POST /jobs/finished": ("scripts/nmas-job-finished",
                            "systemd's OnSuccess/OnFailure for each host job: read job "
                            "health now, not at the reader's next run"),
    # The operator, 2026-10-02: a script that restarts devices (the lab redeploy) declares
    # its planned window through the product's API, after its typed confirmation and before
    # it touches the lab, so the record names a verified identity. The redeploy script is
    # queued work; the host command, the same writer for a person on the host, names it.
    "POST /restarts/planned": ("scripts/nmas-planned-restart",
                               "a script that restarts devices declares its planned window "
                               "here, as a verified identity (the lab redeploy)"),
    # CONCURRENCY_AUDIT R5: the terminal deploy asks before it restarts the service.
    "GET /health/operations": ("scripts/nmas-deploy",
                               "nmas-deploy refuses to restart the service while an "
                               "operation holds a device (exit 10), as Update's gate does"),
    # Today's status bar read both until it left at 7.8 (2026-10-15); kept as the operator's
    # diagnostics, a question put to the operator the same day (whether either goes).
    "GET /identity/status": ("docs/LESSONS.md",
                             "the end-to-end identity diagnostic: does the tunnel forward the "
                             "assertion and does the app verify it; not gated by identity"),
    "GET /settings/integrations/status": ("docs/DEPLOY_LINUX.md",
                                          "a new install's Verify step reads every "
                                          "integration's stored state with curl"),
    "GET /favicon.ico": (None, "requested by browsers by convention; no page "
                               "references it and none needs to"),
    # Today's index: the root address. Its last page link, today's device page's Back to
    # Devices, left with that page at 7.8 (P7-22, 2026-10-17), and no v2 page links to today's
    # pages (C569). P7-27 makes it a redirect into /v2/.
    "GET /": ("app.py", "the root address a person types or bookmarks, and the address "
                        "app.py opens in a browser on a desktop start"),
}

A, B, C, D = "(a) no entry point", "(b) credentials", \
    "(c) never shown", "(d) superseded or dead"

#: (group, reason). Each must leave when it becomes reachable. Empty since 2026-10-15: the
#: last sixteen, each with a v2 home or superseded, were removed at 7.8 (docs/CUTOVER.md,
#: "Removed at 7.8"). A route no page reaches is now given an entry point, declared non-GUI
#: with its consumer, or removed; an entry here is the last resort and raises CEILING.
KNOWN_UNREACHABLE: dict = {}

#: The allowlist's size, pinned. It may only go DOWN: lower it in the same
#: commit that gives a route its entry point or removes it. The GUI doc set
#: the first ceiling at 54 by a coarser method (per path, not per method);
#: this is the measurement, and it lands on 54 by a different route: the
#: per-method split found three halves the path check counted as reached.
# 54 -> 55 on 2026-09-27, and a CORRECTION rather than a loosening: intent
# revert never had an entry point, and was counted as reached because the
# editor's `'/templatize/committed/' + host` matched its stem. A route's
# words after its converter must now appear near the reference.
# 49 -> 47 (2026-10-02): /ai/restart and /server/restart removed (CONCURRENCY_AUDIT R5).
# 47 -> 45 (2026-10-08): /freshness/authorisations and /freshness/authorise removed (Phase 3).
# 45 -> 39 (2026-10-11): the six /netbox/query routes removed (7.8, the first family).
# 39 -> 37 (2026-10-11): /templatize/report's GET and POST removed (7.8).
# 37 -> 32 (2026-10-12): the credential profile JSON routes and /inventory/dependents removed
# (7.8; Credentials › Profiles is their home).
# 32 -> 26 (2026-10-12): /list/variables (4) and /list/compliance_policy (2) removed (7.8).
# 26 -> 24 (2026-10-12): the list data routes (7.8); 24 -> 23: POST /golden/migrate/plan (7.8).
# 23 -> 21 (2026-10-12): /configure/audit_latest and /configure/audit/<id> removed with Configure (7.8).
# 21 -> 17 (2026-10-14): /ai/events (GET and POST clear), /ai/tool_cache_snapshot and
# /ai/report removed with the AI family (D15).
# 17 -> 16 (2026-10-14): GET /backup_stats removed with today's Backups (7.8, C632).
# 16 -> 0 (2026-10-15): the sixteen no page reached, removed at 7.8: /templatize/committed,
# /templatize/rolled-back and its /retries, /templatize/bulk/preview and /apply,
# /templates/revoke/<path>, POST /templates/bindings, /templates/seed_status, /jobs/health,
# POST /inventory/source/<list>, /remote/adopt, /bulk_clear/<id>, POST /drift/check,
# GET /drift/settings, GET /device_lists and POST /templates/preview/<host>.
CEILING = 0

#: Routes BUILT in routes/ and not yet registered on the app, each waiting for the screen that
#: will post it (C2448; the operator, 2026-11-04: one list, each with the artboard it waits for).
#: An endpoint with no page waits for its page (the coordinator's decision of 2026-11-03, as
#: H1's routes waited for H9's tab), and its tests put its blueprint on an app of their own.
#: endpoint -> (the board file under docs/boards/, the artboard, the fidelity record under
#: docs/fidelity/ whose existence means that artboard's screen is built, the reason).
#:
#: "After its artboard's commit" is the record existing: a board-built screen is done only once
#: it is compared with its board (CLAUDE.md, "A board-built screen is compared with its board
#: before it is called done"; tests/test_board_fidelity.py holds every record), so the commit
#: that draws the artboard writes its record, and a listed route still unregistered then fails.
#: A listed route that is registered fails too, so the list only shrinks
#: (tests/ratchet_lists.py, `shrinks`); every built route not registered must be on it.
#:
#: 2026-11-04, three entries: H5's proposal read, approve and decline (routes/heal_proposal_v2.py),
#: waiting for board H's artboard E. They left the same day, with artboard E drawn
#: (docs/fidelity/heal-proposal.md).
PENDING_SCREEN: dict = {}


def pending_problems(pending: dict, built: dict, registered: set, record_exists) -> list:
    """What is wrong with *pending* against what routes/ builds (*built*, {endpoint: module})
    and the app registers (*registered*); *record_exists* answers whether a fidelity record is
    there. Empty when the list is exactly the built-and-unregistered set and no listed route's
    artboard is drawn yet."""
    wrong = []
    unregistered = set(built) - set(registered)
    for e in sorted(unregistered - set(pending)):
        wrong.append(f"{e} ({built[e]}) is built and not registered on the app, and is not on "
                     "PENDING_SCREEN: register it, or list it with the artboard it waits for")
    for e in sorted(set(pending) & set(registered)):
        wrong.append(f"{e} is registered on the app now: remove it from PENDING_SCREEN")
    for e in sorted(set(pending) - set(built)):
        wrong.append(f"{e} is on PENDING_SCREEN and no blueprint in routes/ builds it")
    for e, (_board, artboard, record, _why) in sorted(pending.items()):
        if e in unregistered and record_exists(record):
            wrong.append(f"{e} waits for {artboard}, whose record docs/fidelity/{record} "
                         "exists (the artboard is drawn), and it is still not registered: "
                         "register it in routes/__init__.py with its declarations")
    return wrong


def _record_exists(record: str) -> bool:
    return os.path.isfile(os.path.join(ROOT, "docs", "fidelity", record))


@pytest.fixture(scope="module")
def built():
    from tests.route_references import built_endpoints

    return built_endpoints()


@pytest.fixture(scope="module")
def registered():
    import app as A

    from tests.route_references import registered_endpoints

    return registered_endpoints(A)


class TestBuiltNotRegistered:
    """C2448: a route built in routes/ is registered on the app, or listed in PENDING_SCREEN
    with the artboard it waits for, until that artboard's record exists."""

    def test_the_scan_saw_the_blueprints(self, built, registered):
        """Floors: measured 2026-11-04, 36 route modules whose blueprints build 417 endpoints."""
        assert len(set(built.values())) >= 30, sorted(set(built.values()))
        assert len(built) >= 300, len(built)
        # Anchors each way: a registered blueprint's route is seen as built, and is registered.
        assert built.get("heal_v2.tab") == "routes.heal_v2" and "heal_v2.tab" in registered
        assert "heal_proposal_v2.approve" in built

    def test_the_list_is_exactly_what_waits(self, built, registered):
        assert pending_problems(PENDING_SCREEN, built, registered, _record_exists) == []

    def test_each_entry_names_its_board_artboard_record_and_reason(self):
        for e, (board, artboard, record, why) in PENDING_SCREEN.items():
            assert os.path.isfile(os.path.join(ROOT, "docs", "boards", board)), (e, board)
            assert artboard and record.endswith(".md") and "/" not in record, e
            assert len(why) >= 30, e

    def test_a_planted_unregistered_route_is_found(self):
        """The scan on a planted module: a blueprint with a route nobody registers is built and
        unregistered, so an empty list fails naming it; listed, it passes."""
        import types

        import flask

        from tests.route_references import built_endpoints

        mod = types.ModuleType("routes.planted_v2")
        bp = flask.Blueprint("planted_v2", "routes.planted_v2")
        bp.add_url_rule("/v2/planted/<x>/approve", "approve", lambda x: "", methods=["POST"])
        mod.bp = bp
        mod.borrowed = flask.Blueprint("elsewhere", "routes.elsewhere")    # not this module's
        got = built_endpoints([mod])
        assert got == {"planted_v2.approve": "routes.planted_v2"}
        (said,) = pending_problems({}, got, set(), lambda r: False)
        assert "planted_v2.approve (routes.planted_v2) is built and not registered" in said
        entry = {"planted_v2.approve": ("heal-to-intent.html", "board H, artboard Z",
                                        "planted.md", "a planted route waiting for its screen")}
        assert pending_problems(entry, got, set(), lambda r: False) == []

    def test_a_listed_route_still_unregistered_after_its_artboard_is_drawn_fails(self):
        got = {"planted_v2.approve": "routes.planted_v2"}
        entry = {"planted_v2.approve": ("heal-to-intent.html", "board H, artboard Z",
                                        "planted.md", "a planted route waiting for its screen")}
        (said,) = pending_problems(entry, got, set(), lambda r: r == "planted.md")
        assert "whose record docs/fidelity/planted.md exists" in said

    def test_a_listed_route_that_is_registered_fails(self):
        got = {"planted_v2.approve": "routes.planted_v2"}
        entry = {"planted_v2.approve": ("heal-to-intent.html", "board H, artboard Z",
                                        "planted.md", "a planted route waiting for its screen")}
        (said,) = pending_problems(entry, got, {"planted_v2.approve"}, lambda r: False)
        assert "is registered on the app now: remove it from PENDING_SCREEN" in said


@pytest.fixture(scope="module")
def reach():
    import app as A

    return reachability(A)


def _pairs(reach):
    return {k: v for k, v in reach.items() if not k.startswith("_")}


class TestThePopulation:
    def test_the_scan_saw_the_app_and_the_pages(self, reach):
        """Floors: a scan that found nothing passes every check below. The
        GUI doc's floor was 220 routes, before P.4 removed Jenkins; there are
        212 routes (218 method pairs) now, measured."""
        assert len(_pairs(reach)) >= 210, len(_pairs(reach))
        # The floors are v2's alone, so removing today's pages moves neither (P7-19,
        # 2026-10-15; until then the corpus was today's two pages, 497,320 bytes). Measured
        # 2026-10-15: 119 v2 pages, 3,774,798 bytes with each script they load once.
        assert reach["_v2_pages"] >= 100, reach["_v2_pages"]
        assert reach["_v2_corpus_size"] > 3_000_000, reach["_v2_corpus_size"]
        assert reach["_corpus_size"] >= reach["_v2_corpus_size"]

    def test_anchors(self, reach):
        """Known answers in each direction, including each way a reference is
        found: a fetch literal, a url_for in a form, and a per-method split. Each a v2 page's
        since P7-19 (2026-10-15): today's were POST /deploy/apply, GET /onboard/pending, POST
        /run_command/<ip> and POST /templatize/committed/<path:hostname>."""
        pairs = _pairs(reach)
        # A data-url its script sends (v2 has no fetch literal): Check again, nmas_update.js.
        assert pairs["POST /update/check"] is True
        assert pairs["GET /v2/onboard/discovered"] is True       # a link between v2's pages
        # url_for in a form: a network's Delete (Settings › the network).
        assert pairs["POST /v2/settings/network/<list_name>/delete"] is True
        # A mixed path, both halves, each by its own url_for: the Approve… link's hx-get opens
        # the check (GET, templates_v2.check), its form confirms (POST, templates_v2.approve).
        assert pairs["GET /v2/templates/approve"] is True
        assert pairs["POST /v2/templates/approve"] is True
        # Unreached, the answer each way: a non-GUI route only a script posts to. The
        # unreached allowlist's own anchors (bulk intent's JSON apply, and inventory source's
        # POST, whose GET half was no proof) left at 7.8 on 2026-10-15; the per-method split
        # is driven on a planted page below.
        assert pairs["POST /jobs/finished"] is False
        # The device page's Actions menu loop (`url_for('device_v2.' ~ op)`, one row per op):
        # Seed's card is reached only from its row there (2026-10-03).
        assert pairs["GET /v2/device/<name>/seed"] is True

    def test_a_read_of_a_mixed_path_is_no_proof_of_its_write(self):
        """The per-method split on a planted page, since no shipped mixed path has an
        unreached half left: a page that READS a path reaches its GET, never its POST; the
        same fetch sent as a POST reaches the POST (the control)."""
        from tests.route_references import path_references

        rule = "/inventory/source/<path:list_name>"
        read = "fetch(`/inventory/source/${encodeURIComponent(listName)}`);"
        assert path_references(read, rule, True) == {"GET"}
        write = read.replace(");", ", {method: 'POST'});")
        assert path_references(write, rule, True) == {"POST"}


class TestTheThreeStates:
    def test_every_unreachable_pair_is_classified(self, reach):
        unreached = {k for k, v in _pairs(reach).items() if not v}
        new = sorted(unreached - set(KNOWN_UNREACHABLE) - set(NON_GUI))
        assert new == [], (
            f"no page reaches these, and they are not declared: {new}. Give "
            "each an entry point, or declare it non-GUI with its consumer, or "
            "(last) allowlist it with its group and a reason.")

    def test_no_ghosts(self, reach):
        """An entry that is now reachable must leave, or the list stops
        describing anything."""
        pairs = _pairs(reach)
        ghosts = sorted(k for k in KNOWN_UNREACHABLE if pairs.get(k) is not False)
        assert ghosts == [], f"reachable now, or gone: remove from KNOWN_UNREACHABLE: {ghosts}"

    def test_no_route_is_in_two_states(self, reach):
        pairs = _pairs(reach)
        assert not set(KNOWN_UNREACHABLE) & set(NON_GUI)
        both = sorted(k for k in NON_GUI if pairs.get(k))
        assert both == [], f"a page reaches these, so they are not non-GUI: {both}"

    def test_the_allowlist_is_at_its_ceiling(self):
        assert len(KNOWN_UNREACHABLE) <= CEILING
        assert len(KNOWN_UNREACHABLE) == CEILING, (
            f"the allowlist shrank to {len(KNOWN_UNREACHABLE)}: lower CEILING "
            "to match in the same commit, so the next addition is visible")

    def test_every_entry_has_a_group_and_a_reason(self):
        for key, (group, reason) in KNOWN_UNREACHABLE.items():
            assert group in (A, B, C, D), key
            assert len(reason) >= 30, key


class TestNonGuiConsumers:
    def test_each_named_consumer_references_its_route(self):
        """The reason cannot go stale unnoticed: a consumer that stops
        calling the route turns this red."""
        from tests.route_references import stem

        for key, (consumer, reason) in NON_GUI.items():
            assert len(reason) >= 30, key
            if consumer is None:
                continue
            path = key.split(" ", 1)[1]
            text = open(os.path.join(ROOT, consumer), encoding="utf-8").read()
            assert stem(path) in text, f"{consumer} does not reference {path}"

    def test_only_one_consumer_cannot_be_checked(self):
        assert sum(1 for c, _ in NON_GUI.values() if c is None) <= 1


class TestTailWordsAfterAConverter:
    """A reference to a route's STEM is not a reference to every route under
    it: `/templatize/committed/<h>/revert` was counted reached by the
    editor's `'/templatize/committed/' + host` (found by the result survey,
    2026-09-27). Anchored both ways, from the shipped pages."""

    def test_a_stem_alone_does_not_reach_a_route_with_tail_words(self):
        """The shipped example is gone (the revert route was replaced by
        `/templatize/revert/*` in 7.3, and every route left under the
        editor's stem is genuinely reached), so the property is driven on a
        planted page: the editor's own fetch shape, and the same with its
        tail word (the control)."""
        from tests.route_references import path_references

        rule = "/templatize/committed/<path:hostname>/revert"
        stem_only = "fetch('/templatize/committed/' + encodeURIComponent(h), {method: 'POST'})"
        assert path_references(stem_only, rule, True) == set()
        with_tail = stem_only.replace("(h)", "(h) + '/revert'")
        assert path_references(with_tail, rule, True), "the control: the tail word is read"

    def test_c1143_a_written_url_reaches_only_the_route_its_own_words_name(self):
        """C1143: the Intent tab's commit read as reached with its form's url_for removed,
        because the page's `/v2/device/r2/intent` and the word "commit" elsewhere on it made
        `/v2/device/<name>/intent/commit`. A URL written out whole reaches a route only when
        the route's words are its own path's; the same URL with them is the control, and an
        assembled one keeps reading the words nearby (the test below)."""
        from tests.route_references import path_references

        rule = "/v2/device/<name>/intent/commit"
        page = ('<a href="/v2/device/r2/intent">Intent</a>\n<p>Commit it, then commit '
                'again.</p>\n<button>commit</button>')
        assert path_references(page, rule, True) == set()
        written = page.replace('/v2/device/r2/intent"', '/v2/device/r2/intent/commit"')
        written = written.replace("<a href", '<form method="post" action', 1)
        assert path_references(written, rule, True) == {"POST"}, "the control: its own words"
        joined = ("fetch('/v2/device/' + name + '/intent/commit', {method: 'POST'})")
        assert path_references(joined, rule, True) == {"POST"}, "assembled: the words nearby"

    def test_an_assembled_url_still_reaches_its_route(self, reach):
        """Control: a URL assembled from placeholders reaches each action its tail word names
        nearby, in the shape of the approval card's `/ai/approvals/${id}/${action}` (it left
        with the AI family, D15, and no page assembles one like it now): 'approve' a few
        lines above, 'reject' about 2,500 characters away."""
        from tests.route_references import path_references

        corpus = ("act('approve');\nfetch(`/queue/${id}/${action}`, {method: 'POST'});\n"
                  + " " * 2500 + "act('reject');")
        for rule in ("/queue/<entry_id>/approve", "/queue/<entry_id>/reject"):
            assert path_references(corpus, rule, True) == {"POST"}, rule
        assert path_references(corpus, "/queue/<entry_id>/revert", True) == set()
        # Its shipped anchor, today's intent editor's POST /templatize/committed/<path:hostname>,
        # left at 7.8 (2026-10-17, P7-23). No v2 page assembles a URL from pieces, so the planted
        # corpus above is the control; the Intent tab's commit, in its place, read as reached
        # even with its form's url_for removed (measured at P7-23), so it is no anchor.
