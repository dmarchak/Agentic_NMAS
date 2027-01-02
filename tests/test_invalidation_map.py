"""Stage 7.0 (2): an action that changes state leaves the page showing the
new state (NSOT_STAGE7_GUI.md 6b, and its 7.0 acceptance 3-5).

Three panels were measured showing a stale value on the host, each fixed as
its own bug until then: the device list after onboarding's Verify promoted a
device, the Remote card after a commit, and the drift badge after a run. The
rule is now structural:

* every mutating route DECLARES the data it changes, or `Nothing` with a
  reason (`modules/invalidation.py`), and a new one cannot be added without
  a declaration;
* its response carries the declaration;
* panels SUBSCRIBE to keys (`static/js/nmas_invalidation.js`), re-fetch on
  the response, and a failed re-fetch marks the panel stale with the time
  of the value it still shows.

The design test the GUI doc set, answered here: the wrong-and-looks-right
state is an invalidation declared and subscribed to by nothing (the
`next_ts` shape), so the check is a set difference in BOTH directions with a
floor on each, and the client is EXECUTED (duktape), never read.
"""

import os
import re

import dukpy
import pytest

from modules import invalidation as I
from modules.nsot import remote as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENT = os.path.join(ROOT, "static", "js", "nmas_invalidation.js")

#: Keys a route declares and no panel subscribes to YET, each with the step
#: whose panel will. It only shrinks: a key that gains a subscriber must
#: leave (no ghosts), and its size is pinned.
NOT_YET_SUBSCRIBED = {}
NOT_YET_CEILING = 0  # -4 2026-10-15 (P7-05): lists and active_list, heard by the top bar's network picker (and lists by Settings' scope bar); posture, by Settings › Installation › Access and identity at rest; breakglass, by Credentials' break-glass record card. Before: -1 2026-10-15: bulk_ops, its one writer /bulk_clear removed with the unreached routes (7.8). Before: -1 2026-10-14: backups, its routes removed with today's Backups (7.8, C632). Before: -3 2026-10-14: agent, chat and playbooks, their routes removed with the AI family (D15). Before: -2 2026-10-13: device_files and files, the file routes removed at 7.8 (D16). Before: -1 2026-10-13: quick_actions, its routes removed at 7.8 (D16). Before: -1 2026-10-12: monitoring, its collector routes removed at 7.8. Before: -1 2026-10-12: variables, its routes removed at 7.8. Before: -1 2026-10-10: topology, heard by P.11's Topology map. Before: -1 2026-10-10: credentials, heard by Credentials › Profiles. Before: +1 2026-10-06: breakglass (C539), declared so the export, the drill and the intact check wake job health; its own subscriber comes with C538. Before: -1 2026-10-06: templates, heard by the Templates table (C516). Before: -1 2026-10-05: settings, heard by Needs attention's dashboard settings (P.8 step 8c). Before: -2 2026-10-02: device_state and intent, heard by Needs attention and its count. Before: the redesign's landing subscribes to `netbox` (2026-09-30); C148 retired "staging" with extraction's routes (seed intent replaced them); the freshness panel and Needs attention subscribe to `freshness` (7.2 step 15); Needs attention subscribes to approvals, baselines, pending and rolled_back (7.2 step 11); the golden panel subscribes to `goldens` (C102's rename); C102 retired "discovery" with its routes; C104 "history" with the manual commit

_SUB = re.compile(r"^\s*NMAS\.subscribe\(\s*'([a-z_]+)'\s*,\s*'(\w+)'\s*,\s*(\w+)", re.M)


def shipped_subscriptions() -> list:
    """[(key, name, loader, file)] from the shipped scripts, anchored at the
    start of a line so prose quoting the call is not a subscription."""
    out = []
    # The components (static/js/nmas_*.js): today's generated scripts (static/js/gen), scanned
    # beside them until they left with today's index at 7.8 (2026-10-17, P7-27), are gone.
    comp = os.path.dirname(CLIENT)
    files = sorted(os.path.join(comp, f) for f in os.listdir(comp)
                   if f.startswith("nmas_") and f.endswith(".js"))
    for path in files:
        text = open(path, encoding="utf-8").read()
        for m in _SUB.finditer(text):
            out.append((m.group(1), m.group(2), m.group(3), os.path.basename(path)))
    return out


def store_subscriptions() -> set:
    """The keys Needs attention's background store subscribes to on the SERVER (C3166,
    modules/attention_store.py `mark`, called for every announcement and every route's declared
    invalidation): each key that marks one of its sources to compute again, or (an
    acknowledgement) its page to assemble again. A page's list hears the store's own key,
    `attention`, instead."""
    from modules import attention, attention_store

    return {k for k in I.VOCABULARY
            if attention_store._touched([k]) - {attention_store._UNDECLARED}
            and k in attention.ATTENTION_KEYS}


def history_subscriptions() -> set:
    """C2406: the keys History's sources' writers announce (`history_sources.ANNOUNCED`),
    heard by History's timelines through `history`, which a write announced under any of them
    carries beside them (`invalidation.with_history`), while a page subscribes to it."""
    pages = {k for k, _, _, _ in shipped_subscriptions()}
    return set(I.history_keys()) if I.HISTORY_KEY in pages else set()


def _defined(name: str) -> bool:
    """Defined in a component (the same population `shipped_subscriptions` scans)."""
    pat = re.compile(r"(?:^|\s)(?:async\s+)?function\s+%s\s*\(" % re.escape(name), re.M)
    comp = os.path.dirname(CLIENT)
    paths = [os.path.join(comp, f) for f in os.listdir(comp)
             if f.startswith("nmas_") and f.endswith(".js")]
    return any(pat.search(open(p, encoding="utf-8").read()) for p in paths)


# ── the declarations ────────────────────────────────────────────────────────

class TestEveryMutatingRouteDeclares:
    def test_none_is_undeclared(self):
        import app as A

        assert I.undeclared(A.app) == []

    def test_no_declaration_outlives_its_route(self):
        import app as A

        assert I.ghost_declarations(A.app) == []

    def test_the_population_floor(self):
        """A map read from an app with no routes passes both checks above."""
        import app as A

        assert len(I.mutating_endpoints(A.app)) >= 100
        assert len(I.keys_in_use()) >= 20

    def test_an_undeclared_route_is_found(self):
        """Acceptance 3's control, built in: a mutating route added without
        a declaration is reported, by the same function the suite uses."""
        from flask import Flask

        probe = Flask("probe")

        @probe.route("/probe/change", methods=["POST"])
        def probe_change():
            return "ok"

        @probe.route("/probe/read")
        def probe_read():
            return "ok"

        assert I.undeclared(probe) == ["probe_change"]

    def test_every_key_is_in_the_vocabulary(self):
        assert I.keys_in_use() <= set(I.VOCABULARY)

    def test_no_vocabulary_key_is_a_ghost(self):
        assert set(I.VOCABULARY) <= I.keys_in_use()

    def test_nothing_is_a_reasoned_claim(self):
        nothing = {e: v for e, v in I.DECLARED.items() if isinstance(v, I.Nothing)}
        assert nothing, "no Nothing at all is not the measured state"
        for endpoint, value in nothing.items():
            assert len(value.reason) >= 30, endpoint

    def test_the_three_measured_cases_are_declared(self):
        from modules import deploy_job

        # Onboarding's Verify and the deploy are v2's since today's routes left at 7.8
        # (2026-10-17, P7-25): Verify declares, and a deploy is a job that announces.
        assert "inventory" in I.keys_for("onboard_v2.verify")
        # Capture's record is a job (C3082): the job announces what its commit moved as it ends.
        assert "remote" in I.ANNOUNCERS["capture-record"]
        from modules import device_actions
        assert "remote" in device_actions.RECORD_ANNOUNCE_KEYS
        assert "remote" in deploy_job.DONE_KEYS
        # A restore is a job (today's golden.restore_apply left at 7.8, 2026-10-17): the job
        # announces what it changed as it finishes.
        assert "remote" in deploy_job.RESTORE_DONE_KEYS
        assert "drift" in I.keys_for("settings_v2.diag_drift_check")   # /drift/check/sync until 7.8


# ── the response carries it ─────────────────────────────────────────────────

@pytest.fixture
def client():
    import app as A

    return A.app.test_client()


def _wrote(skip=None):
    """What a refused or a Nothing route must leave as it was: every file of the store
    (test_explain_beta's `_files` over `config.DATA_DIR`, less what *skip* names) and the
    jobs started (`capture_job`'s): a response announcing no invalidation changed nothing."""
    from modules import config
    from modules.nsot import capture_job
    from tests.test_explain_beta import _files
    return _files(config.DATA_DIR, skip), sorted(capture_job._jobs)


def _wrote_in_a_browser():
    """`_wrote`, less the one write a real browser makes by design: on a person's first
    visit the page names the browser's time zone, kept in `time_zones.FILENAME` only while
    none is stored (modules/time_zones.py, "Who sets it"), with its lock file beside it, and
    the temp file its atomic replace writes first (`filestore`'s `mkstemp` prefix, C4710: CI
    #3051 read the store between that write and its rename). They are skipped before they
    are read, never filtered after (C4748: coverage-nightly #97 listed the temp file and its
    rename took it before the read)."""
    from modules import time_zones
    own = {time_zones.FILENAME, time_zones.FILENAME + ".lock"}
    temp = time_zones.FILENAME + ".tmp-"
    return _wrote(lambda name: name in own or name.startswith(temp))


def _push_answers(monkeypatch):
    """Push now (`POST /remote/push`, History's header): a mutating route with one key and a JSON
    answer, its push replaced at its edge (today's /remote/auto-push was the example until it
    left at 7.8, 2026-10-17)."""
    from routes import remote as RR

    monkeypatch.setattr(R, "push", lambda name, actor="": {"ok": True, "pushed": "main"})
    monkeypatch.setattr(RR, "_reread_publication", lambda: None)


def test_c4710_a_browser_s_zone_write_is_excused_whole_and_nothing_else(tmp_path, monkeypatch):
    """C4710: CI #3051 read the store while the zone's atomic replace held its temp file
    (`time_zones.json.tmp-<random>`), so a page drawn in a browser read as having written. The
    zone's file, its lock and its temp file are excused; another file's temp file is not. Each
    store is read in the middle of filestore's own atomic write, between its temp file and
    its rename."""
    from modules import config, filestore, time_zones
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    (tmp_path / (time_zones.FILENAME + ".lock")).write_text("")
    real, seen = os.replace, []

    def mid_write(src, dst):
        seen.append(_wrote_in_a_browser()[0])
        real(src, dst)

    monkeypatch.setattr(filestore.os, "replace", mid_write)
    filestore.write_atomic(str(tmp_path / time_zones.FILENAME), "{}")
    filestore.write_atomic(str(tmp_path / "user_settings.json"), "{}")
    assert seen[0] == {}, "the zone's write, read in its middle, is excused whole"
    assert [k.split(".tmp-")[0] for k in seen[1]] == ["user_settings.json"], seen[1]
    assert list(seen[1])[0].startswith("user_settings.json.tmp-"), seen[1]


def test_c4748_a_zone_temp_file_renamed_after_the_listing_is_never_read(tmp_path, monkeypatch):
    """C4748: coverage-nightly #97 listed `time_zones.json.tmp-<random>`, then the zone's
    rename took it before its bytes were read (FileNotFoundError). The zone's files are not
    read at all; another file's temp file that vanishes mid-read still stops the check."""
    import pathlib
    from modules import config, time_zones
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    real = pathlib.Path.rglob
    listed = {"name": time_zones.FILENAME + ".tmp-gone1234"}

    def listing_then_rename(self, pattern):
        found = list(real(self, pattern))
        ghost = tmp_path / listed["name"]
        ghost.write_text("{}")           # the listing sees it ...
        is_file = ghost.is_file()
        ghost.unlink()                   # ... and the rename takes it before the read
        return found + [ghost] if is_file else found

    monkeypatch.setattr(pathlib.Path, "rglob", listing_then_rename)
    monkeypatch.setattr(pathlib.Path, "is_file", lambda self: True)
    assert _wrote_in_a_browser()[0] == {}, "the zone's temp file is excused without a read"
    listed["name"] = "user_settings.json.tmp-gone1234"
    with pytest.raises(FileNotFoundError):
        _wrote_in_a_browser()


class TestTheResponseCarriesIt:
    def test_header_and_body(self, client, monkeypatch):
        _push_answers(monkeypatch)
        r = client.post("/remote/push", json={"list": "default"})
        assert r.headers.get(I.HEADER) == "remote"
        body = r.get_json()
        assert body["invalidates"] == ["remote"] and body["ok"] is True

    def test_the_response_is_otherwise_unchanged(self, client, monkeypatch):
        """Acceptance 7: nothing about a route changes but the added field."""
        _push_answers(monkeypatch)
        body = client.post("/remote/push", json={"list": "default"}).get_json()
        assert body == {"ok": True, "pushed": "main", "auto_push_offered": True,
                        "invalidates": ["remote"]}

    @pytest.mark.real_identity
    def test_an_identity_refusal_carries_no_header(self, client):
        """The gate refuses before any view runs, so nothing changed, and a
        refusal announcing an invalidation claims a write that did not
        happen (found when the payload check's fixture was refused and its
        refusal carried `invalidates`)."""
        # A confirm that sends to a device (today's /deploy/apply until 7.8, 2026-10-17).
        kept = _wrote()
        r = client.post("/v2/device/s1/deploy/confirm", data={})
        assert _wrote() == kept, "a refused confirm wrote the store or started a job"
        assert r.status_code == 403
        assert I.HEADER not in r.headers
        assert "invalidates" not in (r.get_json() or {})

    def test_a_nothing_route_carries_no_header(self, client):
        # Add device's review (a POST declared Nothing: it builds a plan and creates nothing);
        # the fleet coverage report this used went at 7.8 (2026-10-11).
        kept = _wrote()
        r = client.post("/v2/onboard/preview", data={})
        assert _wrote() == kept, "a route declared Nothing wrote the store or started a job"
        assert I.HEADER not in r.headers

    def test_a_read_carries_no_header(self, client):
        assert I.HEADER not in client.get("/health").headers

    def test_a_read_of_a_mixed_endpoint_carries_no_header(self, monkeypatch):
        """One endpoint serving GET and POST (`monitoring_config` did, then today's general
        settings block, `settings_integrations.general_settings`, until both left at 7.8; no
        endpoint of the app does now, so a probe app is the population). The hook first keyed
        on the endpoint alone, so every read of the panel announced an invalidation and carried
        `invalidates` in its body; `/health` above could not show it, having no write half."""
        from flask import Flask, jsonify

        from modules import reader_wakes

        probe = Flask("probe")
        I.install(probe)

        @probe.route("/probe/mixed", methods=["GET", "POST"])
        def probe_mixed():
            return jsonify({"ok": True})

        monkeypatch.setitem(I.DECLARED, "probe_mixed", ("settings",))
        monkeypatch.setattr(reader_wakes, "wake", lambda keys, by: None)
        c = probe.test_client()
        r = c.get("/probe/mixed")
        assert I.HEADER not in r.headers and "invalidates" not in r.get_json()
        w = c.post("/probe/mixed")
        assert w.headers[I.HEADER] == "settings", "the control: its write half announces"


# ── subscriptions, both directions ──────────────────────────────────────────

class TestSubscriptions:
    def test_the_scan_finds_the_three_cases(self):
        """Floor, and the three measured cases wired by name (the device list's is v2's relay
        since today's in-place redraw left at 7.8)."""
        subs = {(k, loader) for k, _, loader, _ in shipped_subscriptions()}
        assert ("inventory", "relayInventory") in subs
        assert ("remote", "relayRemote") in subs   # today's loadRemotePanel until 7.8
        assert ("drift", "relayDrift") in subs   # today's loadDriftStatus until 7.8

    def test_every_subscription_names_a_declared_key(self):
        """A panel subscribed to a key no route sends is a panel that never
        refreshes, wearing the code that says it does."""
        bad = sorted({k for k, _, _, _ in shipped_subscriptions()} - I.keys_in_use())
        assert bad == []

    def test_every_loader_exists(self):
        missing = [loader for _, _, loader, _ in shipped_subscriptions()
                   if not _defined(loader)]
        assert missing == []

    def test_every_declared_key_has_a_subscriber_or_a_reason(self):
        """A subscriber is a page's panel (the shipped scripts) or, since C3166, Needs
        attention's background store, which hears a key on the server and recomputes what it
        moves (`store_subscriptions`), or, since C2406, History's timelines through `history`
        (`history_subscriptions`)."""
        subscribed = ({k for k, _, _, _ in shipped_subscriptions()} | store_subscriptions()
                      | history_subscriptions())
        orphans = sorted(I.keys_in_use() - subscribed - set(NOT_YET_SUBSCRIBED))
        assert orphans == [], (
            f"declared and subscribed to by nothing: {orphans}. Subscribe a "
            "panel, or record the step that will in NOT_YET_SUBSCRIBED.")

    def test_the_store_subscribes_to_what_moves_a_row_and_nothing_else(self):
        """The control on the server's subscriber: a key that moves a row (an approval, a
        scheduled job's runs) is the store's, a running card's step is not, and the store's own
        key never is (it would mark itself)."""
        got = store_subscriptions()
        assert {"approvals", "scheduled_jobs", "ci_agreement", "credential_health",
                "acknowledgements"} <= got
        assert not {"device_progress", "in_progress", "attention"} & got

    def test_no_ghost_in_the_waiting_list(self):
        subscribed = {k for k, _, _, _ in shipped_subscriptions()}
        ghosts = sorted(set(NOT_YET_SUBSCRIBED) & subscribed)
        gone = sorted(set(NOT_YET_SUBSCRIBED) - I.keys_in_use())
        assert ghosts == [] and gone == [], (ghosts, gone)

    def test_the_waiting_list_only_shrinks(self):
        assert len(NOT_YET_SUBSCRIBED) == NOT_YET_CEILING


# ── the client, executed ────────────────────────────────────────────────────

HARNESS = r"""
var window = {document: null, console: {error: function () {}}};
var doc = {
  els: {},
  getElementById: function (id) { return this.els[id] || null; }
};
function panel(id) {
  var el = {id: id, inserted: [], removed: 0, marker: null,
    insertAdjacentHTML: function (where, html) { this.inserted.push(html);
      this.marker = {parentNode: this}; },
    querySelector: function (sel) { return this.marker; },
    removeChild: function (m) { this.removed++; this.marker = null; }};
  doc.els[id] = el;
  return el;
}
window.document = doc;
"""


def _run(body, **kwargs):
    client = open(CLIENT, encoding="utf-8").read()
    script = (HARNESS + "(function () {\n" + client.replace(
        "})(typeof window !== 'undefined' ? window : this);",
        "})(window);") + "\n})();\nvar NMAS = window.NMAS;\n" + body)
    return dukpy.evaljs(script, **kwargs)


class TestTheClientExecutes:
    def test_the_shipped_file_ends_as_the_harness_expects(self):
        """The harness binds the IIFE to its stub window by replacing the
        file's last line; if that line changes, every test below would run
        against nothing."""
        assert open(CLIENT, encoding="utf-8").read().rstrip().endswith(
            "})(typeof window !== 'undefined' ? window : this);")

    def test_a_response_naming_a_key_runs_the_subscriber(self, client, monkeypatch):
        """Against a REAL response's header, not a hand-typed one."""
        _push_answers(monkeypatch)
        header = client.post("/remote/push", json={"list": "default"}).headers[I.HEADER]
        out = _run("""
          var calls = 0;
          NMAS.subscribe('remote', 'card', function () { calls++; return true; });
          NMAS.subscribe('drift', 'badge', function () { calls += 100; return true; });
          var resp = {marker: 'the response', headers: {get: function (h) {
            return h === 'X-NMAS-Invalidates' ? dukpy['header'] : null; }}};
          var back = NMAS.onResponse(resp);
          [calls, back.marker];
        """, header=header)
        # One subscriber ran, the other did not, and the response passes
        # through unchanged (the fetch wrapper hands it to the caller).
        assert out == [1, "the response"]

    def test_an_htmx_answer_runs_the_subscriber_too(self, client, monkeypatch):
        """C474 (2026-10-05): htmx asks by XHR, which the fetch wrapper never sees, so a v2
        confirm's keys never reached its own page. Its answer's header now reaches the same
        registry, against a REAL response's header."""
        _push_answers(monkeypatch)
        header = client.post("/remote/push", json={"list": "default"}).headers[I.HEADER]
        out = _run("""
          var calls = 0;
          NMAS.subscribe('remote', 'card', function () { calls++; return true; });
          NMAS.subscribe('drift', 'badge', function () { calls += 100; return true; });
          NMAS.onHtmxResponse({detail: {xhr: {responseURL: '/remote/push',
            getResponseHeader: function (h) {
              return h === 'X-NMAS-Invalidates' ? dukpy['header'] : null; }}}});
          NMAS.onHtmxResponse({detail: {}});
          calls;
        """, header=header)
        assert out == 1

    def test_the_htmx_answer_is_heard_where_htmx_announces_it(self):
        src = open(CLIENT, encoding="utf-8").read()
        assert "addEventListener('htmx:afterRequest', onHtmxResponse)" in src

    def test_a_response_with_no_header_runs_nothing(self):
        out = _run("""
          var calls = 0;
          NMAS.subscribe('drift', 'badge', function () { calls++; });
          NMAS.onResponse({headers: {get: function () { return null; }}});
          calls;
        """)
        assert out == 0

    def test_one_panel_on_two_keys_refreshes_once(self):
        out = _run("""
          var calls = 0;
          var f = function () { calls++; return true; };
          NMAS.subscribe('goldens', 'card', f);
          NMAS.subscribe('remote', 'card', f);
          NMAS.invalidate(['goldens', 'remote']);
          calls;
        """)
        assert out == 1

    def test_a_failed_refetch_marks_the_panel_with_the_time_shown(self):
        """Acceptance 5: confidently wrong is worse than behind, so a failure
        says so, with the time of the value still on screen."""
        loaded = 1700000000000
        out = _run("""
          var el = panel('driftPanel');
          NMAS.subscribe('drift', 'badge', function () { return false; },
                         {panel: 'driftPanel', loadedAt: dukpy['loaded']});
          NMAS.invalidate(['drift']);
          var d = new Date(dukpy['loaded']);
          function p(n) { return (n < 10 ? '0' : '') + n; }
          [el.inserted.join(''), p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds())];
        """, loaded=loaded)
        html, shown = out
        assert "Stale" in html and "data-nmas-stale" in html
        assert f"showing the value from {shown}" in html

    def test_a_throwing_loader_is_a_failure_too(self):
        out = _run("""
          var el = panel('p');
          NMAS.subscribe('drift', 'x', function () { throw new Error('boom'); }, {panel: 'p'});
          NMAS.invalidate(['drift']);
          el.inserted.length;
        """)
        assert out == 1

    def test_a_later_success_clears_the_marker(self):
        out = _run("""
          var el = panel('p');
          var ok = false;
          NMAS.subscribe('drift', 'x', function () { return ok; }, {panel: 'p'});
          NMAS.invalidate(['drift']);
          ok = true;
          NMAS.invalidate(['drift']);
          [el.inserted.length, el.removed, el.marker === null];
        """)
        assert out == [1, 1, True]

    def test_the_log_says_what_fired_and_what_it_refreshed(self):
        """Acceptance 6's observable: "no visible change" must be able to tell
        a mechanism that did not fire from one that redrew an identical
        value. The log records the response, its keys, the panels it
        refreshed, and each refresh's outcome."""
        out = _run("""
          NMAS._clock = function () { return 1700000000000; };
          NMAS.subscribe('drift', 'driftBadge', function () { return true; });
          NMAS.subscribe('remote', 'remoteCard', function () { return false; });
          NMAS.onResponse({url: '/drift/check/sync', headers: {get: function () {
            return 'drift,remote'; }}});
          JSON.stringify(NMAS.log());
        """)
        entries = __import__("json").loads(out)
        fired = [e for e in entries if e["event"] == "invalidated"]
        assert fired == [{"event": "invalidated", "url": "/drift/check/sync",
                          "keys": ["drift", "remote"],
                          "panels": ["driftBadge", "remoteCard"],
                          "at": "2023-11-14T22:13:20.000Z"}]
        refreshed = {e["panel"]: e["ok"] for e in entries if e["event"] == "refreshed"}
        assert refreshed == {"driftBadge": True, "remoteCard": False}

    def test_c1311_the_console_prints_the_record_only_when_asked(self):
        """Every refresh printed at info level was noise; the record is kept either way, and
        printed only with `localStorage['nmas.log'] = '1'`."""
        out = _run("""
          var said = [];
          window.console.info = function (m) { said.push(m); };
          NMAS.subscribe('drift', 'x', function () { return true; });
          NMAS.invalidate(['drift']);
          var quiet = said.length, kept = NMAS.log().length;
          window.localStorage = {getItem: function (k) { return k === 'nmas.log' ? '1' : null; }};
          NMAS.invalidate(['drift']);
          [quiet, kept > 0, said.length > 0, said[0].indexOf('NMAS: ') === 0];
        """)
        assert out == [0, True, True, True]

    def test_nothing_fired_is_an_empty_log(self):
        """The other half: a response with no header leaves no entry, so an
        empty log after an action means the mechanism did not fire."""
        out = _run("""
          NMAS.subscribe('drift', 'x', function () { return true; });
          NMAS.onResponse({url: '/drift/status', headers: {get: function () { return null; }}});
          NMAS.log().length;
        """)
        assert out == 0

    def test_a_missing_panel_is_said_not_silent(self):
        out = _run("""
          var said = [];
          window.console.error = function (m) { said.push(m); };
          NMAS.subscribe('drift', 'x', function () { return false; }, {panel: 'gone'});
          NMAS.invalidate(['drift']);
          said.join('');
        """)
        assert "gone" in out
