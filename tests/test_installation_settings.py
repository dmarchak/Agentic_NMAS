"""Settings › Installation (board F) and its Records database card (board F2, approved
2026-10-09 with the operator's three conditions), through the real app, routes and templates on
a temporary store.

- Condition 1: Save and Test answer with the database down or the password wrong; Save never
  opens the database and is recorded in the installation's settings record, a file, as the
  person.
- Condition 2: Test checks what host step 6a made, six checks, and names the one that failed;
  the rest are "not tried". Against a real PostgreSQL 18 (tests/pg_instance.py): all six pass,
  then a wrong password fails the first.
- Condition 3: Replace… states the rotation order (the server first, postgres-rotate.sh) and
  tests at once; the password is never drawn back or recorded.
- The page: under the strict policy, the scope bar's Installation current, the unbuilt tabs and
  cards linked to today's page and saying so.
"""

import json
import os
import re

import pytest

from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)

PW = "a-new-records-password-0123456789"


def _get(n, path):
    r = n["client"].get(path)
    return r, r.get_data(as_text=True)


def _post(n, path, data=None):
    r = n["client"].post(path, data=data or {}, headers={"HX-Request": "true"})
    return r, r.get_data(as_text=True)


def _loaded(n):
    """What the records card drew, as its form sends it back (`loaded`, R17, C813)."""
    from html import unescape
    page = _get(n, "/v2/settings/installation")[1]
    m = re.search(r'id="form-records-db".*?name="loaded" value=\'([^\']*)\'', page, re.S)
    assert m, "the records card draws no loaded field"
    return unescape(m.group(1))


def _card(html):
    m = re.search(r'<section class="card set-card[^"]*" id="records-db".*?</section>', html, re.S)
    assert m, "no records database card"
    return re.sub(r"\s+", " ", m.group(0))


def _no_db(monkeypatch):
    """Any attempt to open the database fails the test: Save must never try."""
    from modules import records_db

    def refuse(*a, **k):
        raise AssertionError("Save opened the database")
    monkeypatch.setattr(records_db, "connect", refuse)


def _record(n):
    p = n["dir"] / "settings_record.jsonl"
    return [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []


def _kept(n):
    """The installation's settings and its settings record as they stand: a tab or card drawn
    is a read, so both stay as they were (the records-stores browser test's own check)."""
    from modules import config
    return config.load_user_settings(), _record(n)


class TestThePage:
    def test_it_draws_under_the_strict_policy_with_installation_current(self, networks):
        from modules import csp

        before = _kept(networks)
        r, html = _get(networks, "/v2/settings/installation")
        assert _kept(networks) == before, "drawing it wrote a setting"
        # The heading names Mercury and the menu's item, the item marked in Settings' side
        # menu (the UX fork's step 11a; it replaced the scope bar's Installation).
        assert r.status_code == 200 and "<h1>Mercury · Connections" in html
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert re.search(r'<a class="set-menu-i on" href="/v2/settings/installation\?tab='
                         r'connections" aria-current="page">Connections</a>', html)
        assert "These settings apply to every network" in html

    def test_no_tab_links_to_today_s_page(self, networks):
        """Boards F to F4: every tab drawn (2026-10-10), so none sends a person to today's
        Settings page; the installation_settings cutover gap is closed."""
        from modules import installation_settings as I
        assert set(I.BUILT_TABS) == {key for key, _label in I.TABS}
        for key, _label in I.TABS:
            before = _kept(networks)
            _r, tab = _get(networks, f"/v2/settings/installation?tab={key}")
            assert _kept(networks) == before, "drawing it wrote a setting"
            assert 'data-todays-page' not in tab.split('id="tab-body"')[1], key

    def test_a_network_s_page_links_installation_here_now(self, networks):
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/network/Branch")
        assert _kept(networks) == before, "drawing it wrote a setting"
        # Settings' side menu's Mercury group (the UX fork's step 11a) opens each of its pages,
        # carrying Branch as C1081's hint: the installation page would otherwise draw the
        # stored choice, Default.
        assert '<a class="set-menu-i" href="/v2/settings/installation?tab=connections' \
               '&amp;via=Branch">Connections</a>' in html


class TestOffAndSave:
    def test_off_says_every_store_is_on_its_files(self, networks, monkeypatch):
        from modules import records_db
        opened = []
        monkeypatch.setattr(records_db, "connect", lambda *a, **k: opened.append(a) or None)
        card = _card(_get(networks, "/v2/settings/installation")[1])
        assert "off: every store on its files" in card and "none yet: every store on its files" in card
        assert "Test needs a host and a password." in card
        assert opened == [], "drawing the card opened the records database"

    def test_save_works_with_the_database_down_and_is_recorded_as_the_person(self, networks,
                                                                             monkeypatch):
        _no_db(monkeypatch)
        r, html = _post(networks, "/v2/settings/installation/records/save",
                        {"records_db_host": "127.0.0.1", "records_db_port": "5433",
                         "records_db_name": "mercury", "records_db_user": "mercury",
                         "loaded": _loaded(networks)})
        card = _card(html)
        assert r.status_code == 200 and "Saved</strong> by" in card
        assert "recorded in the installation's settings record, a file" in card.lower()
        from modules.settings_schema import get_setting
        assert get_setting("records_db_host") == "127.0.0.1"
        (row,) = _record(networks)
        assert row["kind"] == "records_db_save" and row["fields"] == ["records_db_host"]
        assert row["actor"] and row["scope"] == "installation" and "127.0.0.1" not in json.dumps(row)
        assert "not tested yet" in card

    def test_saving_what_is_stored_changes_nothing(self, networks):
        _r, html = _post(networks, "/v2/settings/installation/records/save",
                         {"records_db_host": "", "records_db_port": "5433",
                          "records_db_name": "mercury", "records_db_user": "mercury",
                          "loaded": _loaded(networks)})
        assert "Nothing changed" in _card(html) and _record(networks) == []

    def test_another_persons_change_since_the_card_was_drawn_stands(self, networks):
        """R17 (C813): this person changes the port; another person set the host after this
        card was drawn. The Save writes the port alone, and the host stays theirs."""
        from modules.settings_schema import get_setting, write_settings
        drawn = _loaded(networks)
        write_settings({"records_db_host": "192.0.2.50"}, actor="someone else")
        r, html = _post(networks, "/v2/settings/installation/records/save",
                        {"records_db_host": "", "records_db_port": "5434",
                         "records_db_name": "mercury", "records_db_user": "mercury",
                         "loaded": drawn})
        assert r.status_code == 200, _card(html)
        assert get_setting("records_db_port") == 5434
        assert get_setting("records_db_host") == "192.0.2.50"
        (row,) = _record(networks)
        assert row["fields"] == ["records_db_port"]

    def test_a_field_another_person_moved_is_refused_naming_both_values(self, networks):
        from modules.settings_schema import get_setting, write_settings
        drawn = _loaded(networks)
        write_settings({"records_db_host": "192.0.2.50"}, actor="someone else")
        r, html = _post(networks, "/v2/settings/installation/records/save",
                        {"records_db_host": "192.0.2.60", "records_db_port": "5433",
                         "records_db_name": "mercury", "records_db_user": "mercury",
                         "loaded": drawn})
        card = _card(html)
        assert r.status_code == 409 and "changed after you opened Settings" in card
        assert "&#39;&#39; when you opened it and is &#39;192.0.2.50&#39; now" in card
        assert get_setting("records_db_host") == "192.0.2.50" and _record(networks) == []

    def test_a_save_that_does_not_say_what_it_drew_is_refused(self, networks):
        from modules.settings_schema import get_setting
        r, html = _post(networks, "/v2/settings/installation/records/save",
                        {"records_db_host": "192.0.2.60", "records_db_port": "5433",
                         "records_db_name": "mercury", "records_db_user": "mercury"})
        assert r.status_code == 409 and "did not say what it loaded" in _card(html)
        assert get_setting("records_db_host") == "" and _record(networks) == []

    @pytest.mark.parametrize("field, value, words", [
        ("records_db_port", "70000", "is not a port number"),
        ("records_db_host", "db;rm", "is not a host name or address"),
        ("records_db_name", "", "Database is empty"),
        ("records_db_user", "x y", "is not a PostgreSQL name")])
    def test_a_bad_field_is_refused_naming_it_and_nothing_is_saved(self, networks, field,
                                                                   value, words):
        data = {"records_db_host": "127.0.0.1", "records_db_port": "5433",
                "records_db_name": "mercury", "records_db_user": "mercury", field: value,
                "loaded": _loaded(networks)}
        r, html = _post(networks, "/v2/settings/installation/records/save", data)
        assert r.status_code == 409 and words in _card(html) and "Nothing was changed" in html
        assert _record(networks) == []


class TestReplace:
    def test_the_form_states_the_rotation_order_first(self, networks, monkeypatch):
        from modules import records_db
        opened = []
        monkeypatch.setattr(records_db, "connect", lambda *a, **k: opened.append(a) or None)
        _r, html = _get(networks, "/v2/settings/installation/records/replace")
        assert opened == [], "opening Replace's form opened the records database"
        text = re.sub(r"\s+", " ", html)
        assert text.index("On the server first:") < text.index("Then here:")
        assert "scripts/host-steps/postgres-rotate.sh" in text and "Replace and Test" in text

    def test_a_password_the_server_could_not_have_is_refused(self, networks):
        r, html = _post(networks, "/v2/settings/installation/records/replace",
                        {"records_db_password": "short"})
        assert r.status_code == 409 and "24 characters or more" in html
        assert "The password Mercury holds is unchanged" in html and _record(networks) == []

    def test_replace_stores_records_without_the_value_and_tests_at_once(self, networks,
                                                                       monkeypatch):
        from modules import records_db
        from modules.secrets_store import get_secret

        monkeypatch.setattr(records_db, "test_connection", lambda: {
            "ok": False, "steps": [{"name": "connect", "ok": False, "detail": "no host"}],
            "error": "connect: no host"})
        r, html = _post(networks, "/v2/settings/installation/records/replace",
                        {"records_db_password": PW})
        assert r.status_code == 200 and "Password replaced</strong> by" in html
        assert get_secret("records_db_password") == PW and PW not in html
        (row,) = _record(networks)
        assert row["kind"] == "records_db_replace" and PW not in json.dumps(row)
        assert "Test failed" in html and "connect: no host" in html


@pytest.fixture(scope="module")
def pg():
    from tests import pg_instance

    inst = pg_instance.start()
    yield inst
    inst.stop()


class TestAgainstARealPostgreSQL:
    """Condition 2 end to end: Save, Replace (which tests), then a wrong password."""

    def test_six_checks_pass_then_a_wrong_password_names_the_first(self, networks, pg):
        from tests import pg_instance

        _post(networks, "/v2/settings/installation/records/save",
              {"records_db_host": "127.0.0.1", "records_db_port": str(pg.port),
               "records_db_name": "mercury", "records_db_user": "mercury",
               "loaded": _loaded(networks)})
        _r, html = _post(networks, "/v2/settings/installation/records/replace",
                         {"records_db_password": pg_instance.MERCURY_PW})
        card = _card(html)
        assert "Test passed" in card and "answering" in card and "PostgreSQL 18." in card
        assert card.count(">pass<") == 6 and "FAILS" not in card
        # The answer is kept: the page drawn again shows it, by whom and when.
        page = _card(_get(networks, "/v2/settings/installation")[1])
        assert "answering" in page and "tested" in page and page.count(">pass<") == 6
        # The server first, Mercury not yet: the password Mercury holds no longer works.
        from modules.secrets_store import set_secret
        set_secret("records_db_password", "wrong-" + pg_instance.MERCURY_PW)
        _r, html = _post(networks, "/v2/settings/installation/records/test")
        card = _card(html)
        assert "not answering" in card and card.count(">FAILS<") == 1
        assert card.count(">not tried<") == 5 and "password authentication failed" in card
        assert "wrong-" not in card

    def test_save_with_nothing_listening_still_saves_and_test_says_so(self, networks, pg):
        from tests import pg_instance

        _r, html = _post(networks, "/v2/settings/installation/records/save",
                         {"records_db_host": "127.0.0.1",
                          "records_db_port": str(pg_instance._free_port()),
                          "records_db_name": "mercury", "records_db_user": "mercury",
                          "loaded": _loaded(networks)})
        assert "Saved</strong> by" in _card(html)
        from modules.secrets_store import set_secret
        set_secret("records_db_password", pg_instance.MERCURY_PW)
        _r, html = _post(networks, "/v2/settings/installation/records/test")
        assert "did not accept the connection" in _card(html)


# ── C617: no product text sends a person to today's Settings > Integrations ────────────────

#: Every separator a text has used for it: ">", "→", "›", and "->" (C622: the first scan
#: missed `nsot/platform.py`'s "Settings -> Integrations").
TODAYS_SETTINGS = re.compile(r"Settings\s*(?:->|>|→|›)\s*Integrations")


def _strings_naming_todays_settings(paths):
    """Every string constant in *paths* (parsed, never grepped) naming today's Settings >
    Integrations, as (file, text). Docstrings are not screen text and are left out."""
    import ast
    out = []
    for p in paths:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef,
                                  ast.AsyncFunctionDef))
                and n.body and isinstance(n.body[0], ast.Expr)
                and isinstance(n.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and id(node) not in docs and TODAYS_SETTINGS.search(node.value):
                out.append((str(p), node.value))
    return out


def _section(html, sid):
    m = re.search(rf'<section class="card set-card[^"]*" id="{sid}".*?</section>', html, re.S)
    assert m, f"no {sid} card"
    import html as html_mod
    return html_mod.unescape(re.sub(r"\s+", " ", m.group(0)))


UNHEALTHY = {"healthy": False, "canary_handlers_checked": 3, "canary_leaking": 1,
             "canary_leaking_detail": [{"handler": "StreamHandler",
                                        "leaked_shapes": ["password"], "ok": False}],
             "redaction_failures": 0, "first_failure_at": "", "last_failure_at": "",
             "last_error": "", "log_handlers_total": 3, "log_handlers_unprotected": 1,
             "unprotected_handler_types": ["StreamHandler"]}


class TestDiagnostics:
    """Board F4 (signed off 2026-10-10), Diagnostics: redaction (C624), drift checks, in flight
    and the app's log, nothing on the tab sending a person to today's page."""

    def test_the_tab_draws_its_four_cards_and_no_link_to_today_s_page(self, networks):
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/installation?tab=diagnostics")
        assert _kept(networks) == before, "drawing it wrote a setting"
        for sid in ("diag-redaction", "diag-drift", "diag-inflight", "diag-log"):
            _section(html, sid)
        assert 'data-todays-page' not in html.split('id="tab-body"')[1]

    def test_the_app_log_sits_in_line_and_last_says_how_long_ago(self, networks, monkeypatch):
        """C664: the app's log is a card like the others, not a full-width row. C666: the drift
        check's Last column says how long ago; what the run found is on hover, and a failed run
        says "failed" with its words on hover."""
        from modules import installation_diagnostics as D
        before = _kept(networks)
        html = _get(networks, "/v2/settings/installation?tab=diagnostics")[1]
        assert _kept(networks) == before, "drawing it wrote a setting"
        assert '<section class="card set-card" id="diag-log"' in html
        words = "3 devices drifted: r1 (2 sections), r2 (1 section), s1 (4 sections); see Needs"
        for ok in (True, False):
            monkeypatch.setattr(D, "drift", lambda ok=ok: {
                "interval_s": 14400, "choices": [(14400, "4 hours")],
                "changed": {"last": None, "rows": [], "problem": ""}, "rows": [{
                    "name": "Default", "state": "idle", "why": "", "disabled_by": "",
                    "disabled_at": "", "last_iso": "2026-10-11T01:00:00Z", "last_words": words,
                    "last_ok": ok, "next_iso": "2026-10-11T05:00:00Z"}]})
            card = _get(networks, "/v2/settings/installation?tab=diagnostics")[1]
            row = re.search(r"<td>[^<]*<time class=\"stamp\".*?</td>",
                            card[card.index('id="diag-drift"'):], re.S).group(0)
            assert words not in re.sub(r'title="[^"]*"', "", row), row
            # Premise corrected (C4540): an age's hover says the instant as a clock's does.
            assert f'title="2026-10-11 01:00:00 UTC · {words}"' in row, row
            assert ("failed" in row) is (not ok)

    def test_redaction_healthy_and_not_and_its_needs_attention_row(self, networks, monkeypatch):
        from modules import attention, redact
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/redaction")[1],
                        "diag-redaction")
        assert "healthy" in card and "NOT healthy" not in card
        assert attention.redaction_source()["rows"] == [], "healthy: a state, never a row"
        monkeypatch.setattr(redact, "health", lambda: dict(UNHEALTHY))
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/redaction")[1],
                        "diag-redaction")
        assert "NOT healthy" in card and "StreamHandler (password)" in card
        (row,) = attention.redaction_source()["rows"]
        assert row["level"] == "danger" and "StreamHandler" in row["cause"]
        assert row["action"]["href"] == "/v2/settings/installation?tab=diagnostics"
        assert attention.CLEARS[("redaction", "unhealthy")][0] == ("resolves",)

    def test_c870_the_redaction_card_says_when_redaction_first_failed(self, networks,
                                                                       monkeypatch):
        """C870: the card drew the count and the last failure only; since start-up, the first
        is when to read the logs from."""
        from modules import redact
        failed = dict(UNHEALTHY, redaction_failures=3, first_failure_at="2026-12-25T01:02:03Z",
                      last_failure_at="2026-12-25T04:05:06Z", last_error="TypeError")
        monkeypatch.setattr(redact, "health", lambda: dict(failed))
        page = _get(networks, "/v2/settings/installation/diagnostics/redaction")[1]
        card = _section(page, "diag-redaction")
        words = " ".join(re.sub(r"<[^>]+>", " ", card).split())
        said = re.search(r"Failures (3 since start-up, .*?) ?: TypeError", words)
        assert said and said.group(1).startswith("3 since start-up, the first "), words
        # The count and the error drawn are redaction's own health, as it reports them.
        health = redact.health()
        assert f"Failures {health['redaction_failures']} since start-up" in words and \
            f": {health['last_error']}" in words, (words, health)
        assert "2026-12-25T01:02:03Z" in page and "2026-12-25T04:05:06Z" in page, \
            "each time drawn, its UTC on the hover"
        once = dict(failed, redaction_failures=1, first_failure_at="2026-12-25T04:05:06Z")
        monkeypatch.setattr(redact, "health", lambda: dict(once))
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/redaction")[1],
                        "diag-redaction")
        assert "1 since start-up, at " in card and "the first" not in card, card
        # Drawing the card, failure words and all, notes no redaction failure of its own.
        assert redact._failures["count"] == 0, redact._failures             # noqa: SLF001

    def test_the_drift_schedule_saves_one_of_its_choices_and_records_it(self, networks):
        from modules import installation_settings as I
        from modules.drift_check import _get_interval
        _r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/interval",
                         {"interval_s": "7200"})
        assert int(_get_interval()) == 7200 and "Saved by" in _section(html, "diag-drift")
        assert I.changes(kinds=("drift_interval",))["rows"][0]["fields"] == [
            "drift_check_interval"]
        r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/interval",
                        {"interval_s": "60"})
        assert r.status_code == 409 and ("is not one of the drift schedule's choices"
                                         in _section(html, "diag-drift"))
        assert int(_get_interval()) == 7200

    def test_a_network_turned_off_and_on_says_who_and_is_recorded(self, networks):
        from modules import installation_settings as I
        from modules.drift_check import _is_disabled
        _r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/Branch/off")
        assert _is_disabled("Branch") and "turned off by" in _section(html, "diag-drift")
        assert I.changes(kinds=("drift_off",))["rows"][0]["network"] == "Branch"
        _r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/Branch/on")
        assert not _is_disabled("Branch")
        r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/Nowhere/off")
        assert r.status_code == 409 and "'Nowhere' is not a network" in _section(html, "diag-drift")

    def test_check_now_starts_one_in_the_background_and_refuses_a_second(self, networks,
                                                                         monkeypatch):
        from modules.drift_check import get_checker
        started = []
        monkeypatch.setattr(get_checker(), "trigger", lambda name="": started.append(name))
        _r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/Default/check")
        assert started == ["Default"] and "redraws when it finishes" in html
        monkeypatch.setattr(get_checker(), "is_running", lambda name="": True)
        r, html = _post(networks, "/v2/settings/installation/diagnostics/drift/Default/check")
        assert r.status_code == 409 and "already running" in html and started == ["Default"]

    def test_a_recorded_drift_run_is_announced(self, networks, monkeypatch):
        from modules import invalidation
        from modules.drift_check import get_checker
        heard = []
        monkeypatch.setattr(invalidation, "announce", lambda keys, by, ok=True: heard.append(
            (tuple(keys), by)))
        get_checker().record("Default", {"ok": True, "summary": "0 drifted"})
        assert heard == [(("drift",), "drift-check")]

    @pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0,
                        reason="chmod does not stop root from reading (C2479: act runs as root)")
    def test_the_app_log_reads_its_tail_filtered_and_says_absent_and_unreadable(
            self, networks, monkeypatch, tmp_path):
        from modules import app_log
        log = tmp_path / "device_manager.log"
        monkeypatch.setattr(app_log, "path", lambda: str(log))
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/log")[1],
                        "diag-log")
        assert "does not exist yet" in card
        log.write_text("".join(f"line {i} {'WARNING' if i % 2 else 'INFO'}\n"
                               for i in range(600)))
        written = log.read_bytes()
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/log?lines=200"
                                       "&contains=warning")[1], "diag-log")
        assert "100 of the last 200 lines contain \"warning\"" in card
        assert "line 599 WARNING" in card and "line 598 INFO" not in card
        assert log.read_bytes() == written, "reading the tail changed the log"
        log.chmod(0)
        try:
            card = _section(_get(networks, "/v2/settings/installation/diagnostics/log")[1],
                            "diag-log")
            assert "could not be read" in card
        finally:
            log.chmod(0o600)

    def test_in_flight_reads_every_network(self, networks, monkeypatch):
        from modules.nsot import device_ops
        read = []

        def in_flight(name, now):
            read.append(name)
            return [{"device": "r2", "operation": "deploy", "words": "deploy", "actor": "op@x",
                     "step_words": "verify", "held_for_s": 125, "stalled": False}] \
                if name == "Branch" else []
        monkeypatch.setattr(device_ops, "in_flight", in_flight)
        card = _section(_get(networks, "/v2/settings/installation/diagnostics/inflight")[1],
                        "diag-inflight")
        assert "1 running" in card and "r2" in card and "Branch" in card and "2 min 5 s" in card
        assert "could not be read" not in card, "a network with no receipts yet is not unread"
        assert set(read) == {"Default", "Branch", "Lab-3", "Remote"}, read


class TestAccessAndIdentity:
    """Board F4, decision A (signed off 2026-10-10): read-only by design; Record this decision
    (ratify) the one control, writing the value in force and recorded (C625)."""

    def test_the_tab_draws_the_twelve_gates_and_nothing_to_change_them(self, networks):
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/installation?tab=access")
        assert _kept(networks) == before, "drawing it wrote a setting"
        gates = _section(html, "card-gates")
        assert "12 of 12 on" in gates and gates.count(">on<") == 12
        for sid in ("card-access", "card-services", "card-requests", "card-you"):
            _section(html, sid)
        body = html.split('id="tab-body"')[1]
        assert 'data-todays-page' not in body
        inputs = re.findall(r"<input[^>]*>", body)
        assert inputs and all('type="hidden"' in i for i in inputs), "read-only: hidden keys only"
        assert "Record this decision" in gates and "defaulted, nobody decided" in gates

    def test_record_this_decision_writes_the_value_in_force_and_records_who(self, networks):
        from modules import installation_settings as I
        from modules.settings_schema import get_setting, origin_of
        assert origin_of("require_identity_for_reveal") != "file"
        _r, html = _post(networks, "/v2/settings/installation/access/record",
                         {"keys": ["require_identity_for_reveal", "require_person_for_reveal"]})
        assert origin_of("require_identity_for_reveal") == "file"
        assert get_setting("require_identity_for_reveal") is True, "the value in force, unchanged"
        rec = I.changes(kinds=("ratify",))["rows"][0]
        assert rec["fields"] == ["require_identity_for_reveal", "require_person_for_reveal"]
        assert "Recorded" in html and "recorded by" in _section(html, "card-gates")

    def test_at_rest_it_reads_again_on_posture_and_a_result_stays(self, networks):
        """P7-05: Record this decision announces `posture`; the cards at rest read again on it
        through `settings_v2.install_access`, and a result (recorded or refused) does not, so
        the read never wipes the answer it drew."""
        from modules import csp
        from modules import invalidation as I

        def head(html):
            return re.search(r'<div id="install-access"[^>]*>', html).group(0)

        page = _get(networks, "/v2/settings/installation?tab=access")[1]
        assert 'hx-trigger="nmas:posture from:body"' in head(page)
        assert 'hx-get="/v2/settings/installation/access"' in head(page)
        r, alone = _get(networks, "/v2/settings/installation/access")
        assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert "nmas:posture from:body" in head(alone) and "defaulted, nobody decided" in alone
        r, done = _post(networks, "/v2/settings/installation/access/record",
                        {"keys": ["require_identity_for_reveal", "require_person_for_reveal"]})
        assert "posture" in r.headers[I.HEADER].split(",") and "Recorded" in done
        assert "nmas:posture" not in head(done), "the result stays where it was drawn"
        r, refused = _post(networks, "/v2/settings/installation/access/record",
                           {"keys": ["netbox_url"]})
        assert r.status_code == 409 and "nmas:posture" not in head(refused)
        again = _section(_get(networks, "/v2/settings/installation/access")[1], "card-gates")
        assert "recorded by" in again, "read again, it draws what was recorded"

    def test_a_setting_that_is_not_access_or_identity_is_refused(self, networks):
        from modules.settings_schema import origin_of
        r, html = _post(networks, "/v2/settings/installation/access/record",
                        {"keys": ["netbox_url"]})
        from modules import installation_settings as I
        assert r.status_code == 409 and "is not an access or identity setting" in html
        assert origin_of("netbox_url") == "default" and I.changes(kinds=("ratify",))["rows"] == []

    def test_a_gate_turned_off_is_said_and_chosen(self, networks):
        from modules.settings_schema import write_settings
        write_settings({"require_person_for_configure": False}, actor="test")
        before = _kept(networks)
        gates = _section(_get(networks, "/v2/settings/installation?tab=access")[1], "card-gates")
        assert _kept(networks) == before, "drawing it wrote a setting"
        assert "1 gate off" in gates and ">OFF<" in gates and "chosen: differs" in gates

    def test_the_requests_card_says_both_checks_read_only(self, networks):
        """C2611: the two checks every request meets (`request_origin`), drawn on the tab, read
        only; off by default, each said as a warning, then as set in the settings file (an
        IPv4 address and an IPv6 one among the names, as `request_origin` lower-cases and
        unbrackets them)."""
        from modules.settings_schema import write_settings
        card = _section(_get(networks, "/v2/settings/installation?tab=access")[1],
                        "card-requests")
        assert ">any<" in card and "nothing stops DNS rebinding" in card
        assert "NOT refused" in card and "defaulted, nobody decided" in card
        assert "Record this decision" in card
        assert not re.findall(r'<input(?![^>]*type="hidden")[^>]*>', card), "read-only"
        write_settings({"allowed_host_names": "Mercury.example.net, 192.0.2.5, [2001:db8::5], "
                                              "localhost",
                        "require_same_origin_writes": True}, actor="test")
        card = _section(_get(networks, "/v2/settings/installation?tab=access")[1],
                        "card-requests")
        assert ('<span class="mono">mercury.example.net, 192.0.2.5, 2001:db8::5, localhost'
                '</span>') in card, card
        # What the card draws is what every request is checked against, not a copy of it.
        from modules import request_origin
        assert f'<span class="mono">{", ".join(request_origin.allowed_hosts())}</span>' in card
        assert request_origin.same_origin_required() is True and ">refused<" in card
        assert "a request addressed to any other name is refused" in card
        assert ">refused<" in card and "come from Mercury’s own pages" in card
        assert "chosen: differs" in card and "Record this decision" not in card

    def test_a_key_cache_outside_its_bounds_is_said(self, networks, monkeypatch):
        from modules import identity
        monkeypatch.setattr(identity, "jwks_ttl",
                            lambda: (3600, "cf_access_jwks_ttl 0 is outside 300 to 86400 seconds"))
        built = []
        monkeypatch.setattr(identity, "_get_jwks_client", lambda: built.append(1))
        card = _section(_get(networks, "/v2/settings/installation?tab=access")[1], "card-access")
        assert built == [], "drawing the tab fetched the access proxy's keys"
        assert "the stored value is not used" in card and "0 is outside 300 to 86400" in card


NB_CACHE = {"devices": [
    {"hostname": "nb1", "device_type": "cisco_xe", "ip": "192.0.2.31", "role": "router",
     "_platform": "cisco-ios-xe", "_role_slug": "router"},
    {"hostname": "nb2", "device_type": "cisco_ios", "ip": "192.0.2.32", "role": "switch",
     "_platform": "cisco-ios", "_role_slug": "access-switch"}],
    "skipped": [{"name": "nb3", "field": "platform",
                 "reason": "platform 'nexus' is not in the platform map — skipped"}]}


@pytest.fixture
def netbox_branch(networks, monkeypatch):
    """Branch takes its devices from NetBox, its last inventory NB_CACHE: read through the
    module's own seams, so nothing asks NetBox or refreshes."""
    from modules import platform_maps as P
    from modules.inventory import source_config
    monkeypatch.setattr(source_config, "is_netbox_sourced", lambda name: name == "Branch")
    monkeypatch.setattr(P, "_cached", lambda name: json.loads(json.dumps(NB_CACHE)))
    refreshed = []
    import modules.inventory as inv
    monkeypatch.setattr(inv, "invalidate", lambda name="": None)
    monkeypatch.setattr(inv, "refresh_async", lambda name: refreshed.append(name))
    return refreshed


def _platform_form(**over):
    """The platform card's form as the page sends it: both rows as drawn, then *over*."""
    form = {"kind": "platforms", "slug": ["cisco-ios", "cisco-ios-xe"],
            "driver": ["cisco_ios", "cisco_xe"], "dialect": ["cisco_ios", "cisco_iosxe"],
            "transport": ["ssh", "ssh"], "netconf": ["cisco-ios-xe"], "default_driver": ""}
    form.update(over)
    return form


class TestPlatformsAndRoles:
    """Board F4, decision B with the operator's validation (2026-10-10): drivers chosen, never
    typed; Preview changes names every device moved; a Test of one read-only session; the
    confirm bound to the preview."""

    def test_the_tab_offers_only_supported_drivers_and_known_dialects(self, networks):
        from modules import platform_maps as P
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/installation?tab=platforms")
        assert _kept(networks) == before, "drawing it wrote a setting"
        card = _section(html, "card-platform-map")
        assert not re.search(r'<input[^>]*name="(new_)?driver"', card), "a driver is never typed"
        for d in P.supported_drivers():
            assert f"<option>{d}</option>" in card or f"<option selected>{d}</option>" in card
        assert "cisco_iosxe" in card and "cisco_ios_xe" not in card, "dialects, not folders"
        _section(html, "card-role-map")

    def test_a_driver_change_previews_each_device_it_moves(self, networks, netbox_branch):
        from modules.settings_schema import get_setting
        before = get_setting("platform_map")
        _r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                         _platform_form(driver=["cisco_ios", "cisco_ios"]))
        assert get_setting("platform_map") == before, "a preview saved the platform map"
        pv = re.sub(r"<[^>]+>", "", _section(html, "card-platforms-preview"))
        assert "1 device changes" in pv and "nb1" in pv and "cisco_xe → cisco_ios" in pv
        assert "nb2" not in pv.split("The devices")[1].split("</table>")[0]
        assert "keep the driver their list names" in pv and "Default" in pv
        assert "Test with" in pv and 'value="Branch|nb1|cisco_ios"' in html

    def test_the_preview_is_drawn_under_the_platform_map_and_the_page_brought_to_it(
            self, networks, netbox_branch):
        """C2981 (the operator, the Lab 9 sitting, 2026-11-10): the preview was the region's
        last element, below Roles, and four previews went unseen. It is drawn directly under
        the Platform map card, and the form's swap names it as what to bring into view."""
        _r, page = _get(networks, "/v2/settings/installation?tab=platforms")
        form = re.search(r'<form[^>]*hx-post="/v2/settings/installation/platforms/preview"[^>]*>',
                         page).group(0)
        assert 'hx-swap="outerHTML show:#card-platforms-preview:top"' in form
        _r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                         _platform_form(new_slug="linux", new_driver="cisco_ios",
                                        new_dialect="cisco_ios", new_transport="ssh"))
        at = [html.index(f'id="{i}"') for i in ("card-platform-map", "card-platforms-preview",
                                                 "card-role-map")]
        assert at == sorted(at), "the preview sits between the Platform map and Roles"
        assert html.count('id="card-platforms-preview"') == 1
        # The preview's own Save, pressed as the card sends it: its answer is drawn at the
        # top of the tab (the swap brings the page there), and the map then holds the
        # platform, on the page and in the settings.
        import html as html_mod
        from modules.settings_schema import get_setting
        card = re.search(r'<section[^>]*id="card-platforms-preview".*?</section>', html,
                         re.S).group(0)
        assert 'hx-swap="outerHTML show:top"' in card
        proposal = html_mod.unescape(re.search(r'name="proposal" value="([^"]*)"',
                                               card).group(1))
        fp = re.search(r'name="fingerprint" value="([^"]*)"', card).group(1)
        r, out = _post(networks, "/v2/settings/installation/platforms/apply",
                       {"proposal": proposal, "fingerprint": fp})
        assert r.status_code == 200 and out.index("<strong>Saved</strong>") < out.index(
            'id="card-platform-map"')
        assert get_setting("platform_map")["linux"]["netmiko_device_type"] == "cisco_ios"
        _r, again = _get(networks, "/v2/settings/installation?tab=platforms")
        assert '<span class="mono">linux</span>' in _section(again, "card-platform-map")

    def test_adding_a_platform_loads_what_was_skipped(self, networks, netbox_branch):
        from modules.settings_schema import get_setting
        _r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                         _platform_form(new_slug="nexus", new_driver="cisco_ios",
                                        new_dialect="cisco_ios", new_transport="ssh"))
        assert "loaded after this: 1" in _section(html, "card-platforms-preview")
        assert "nexus" not in get_setting("platform_map"), "a preview added the platform"

    def test_removing_a_platform_in_use_and_an_unsupported_driver_are_refused(
            self, networks, netbox_branch):
        r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                        _platform_form(remove="cisco-ios"))
        assert r.status_code == 409 and "cisco-ios is used by nb2 (Branch)" in html
        r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                        _platform_form(driver=["cisco_ios", "juniper_junos"]))
        import html as html_mod
        assert r.status_code == 409 and "'juniper_junos' is not one Mercury supports" in html_mod.unescape(html)

    def test_roles_are_netbox_s_and_no_role_change_is_previewed_here(self, networks,
                                                                    netbox_branch):
        """C665: a device's kind is its NetBox Device Role's `mercury_kind`; the role map
        this card edited is gone, and a role post is refused naming where to set it."""
        _r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                         {"kind": "roles", "slug": ["access-switch", "router"],
                          "role": ["router", "router"]})
        import html as html_mod
        text = html_mod.unescape(re.sub(r"<[^>]+>", "", html))
        assert "roles are NetBox's" in text and "mercury_kind" in text
        assert 'id="card-platforms-preview"' not in html
        # Refused: nothing is refreshed and nothing is recorded.
        assert netbox_branch == [] and _record(networks) == []

    def test_the_confirm_is_bound_writes_records_and_refreshes(self, networks, netbox_branch):
        from modules import installation_settings as I
        from modules.settings_schema import get_setting
        _r, html = _post(networks, "/v2/settings/installation/platforms/preview",
                         _platform_form(driver=["cisco_ios", "cisco_ios"]))
        proposal = re.search(r'name="proposal" value="([^"]*)"', html).group(1)
        fp = re.search(r'name="fingerprint" value="([^"]*)"', html).group(1)
        import html as html_mod
        proposal = html_mod.unescape(proposal)
        r, out = _post(networks, "/v2/settings/installation/platforms/apply",
                       {"proposal": proposal, "fingerprint": "0" * 16})
        assert r.status_code == 409 and "moved since the preview" in html_mod.unescape(out)
        assert get_setting("platform_map")["cisco-ios-xe"]["netmiko_device_type"] == "cisco_xe"
        _r, out = _post(networks, "/v2/settings/installation/platforms/apply",
                        {"proposal": proposal, "fingerprint": fp})
        assert get_setting("platform_map")["cisco-ios-xe"]["netmiko_device_type"] == "cisco_ios"
        assert netbox_branch == ["Branch"] and "Refreshing Branch" in out
        rec = I.changes(kinds=("platforms_map",))["rows"][0]
        assert rec["devices_changed"] == 1 and "platform_map" in rec["fields"]

    def test_the_test_reads_one_device_with_the_new_driver(self, networks, monkeypatch):
        from modules.nsot import reads
        run = "20261015T000000000000Z-" + "a" * 32       # a run id's real shape (C785)
        asked = []
        monkeypatch.setattr(reads, "start", lambda net, hosts, cmds, actor, **kw: (
            asked.append((net, hosts, cmds, kw.get("drivers"))) or {"job": "j1", "run": run}))
        _r, html = _post(networks, "/v2/settings/installation/platforms/test",
                         {"target": "Branch|nb1|cisco_ios"})
        assert asked == [("Branch", ["nb1"], ["show version"], {"nb1": "cisco_ios"})]
        assert "testing" in html and "nmas:reads" in html
        monkeypatch.setattr(reads, "get", lambda net, run_id: {
            "state": "done", "devices": ["nb1"], "drivers": {"nb1": "cisco_ios"},
            "results": {"nb1": {"state": "answered", "took_s": 2.1, "answers": [
                {"command": "show version", "state": "answered",
                 "answer": "Cisco IOS XE Software, Version 17.9\nline 2"}]}}})
        _r, html = _get(networks, f"/v2/settings/installation/platforms/test/Branch/{run}")
        assert "passed" in html and "through <span class=\"mono\">cisco_ios</span>" in html
        assert "Version 17.9" in html


#: Where the preview card and the Roles card are in the window, and whether the page moved.
PLATFORMS_JS = """
var pv = document.querySelector('#card-platforms-preview');
var roles = document.querySelector('#card-role-map');
var r = pv ? pv.getBoundingClientRect() : null;
return {drawn: !!pv, top: r ? Math.round(r.top) : null, height: window.innerHeight,
        scrolled: Math.round(window.scrollY || document.documentElement.scrollTop),
        before_roles: !!(pv && roles && (pv.compareDocumentPosition(roles) & 4)),
        words: pv ? pv.querySelector('h2').textContent : ''};
"""
PLATFORMS_SETTLED = ("return !!window.htmx && !document.querySelector("
                     "'.htmx-swapping, .htmx-settling, .htmx-request')")


def test_add_brings_the_preview_into_view_in_a_real_browser(networks, netbox_branch):
    """C2981, in a real browser, in a window shorter than the Platform map card: a new
    platform typed and Add pressed. The preview card is drawn under the Platform map, above
    Roles, and its heading is inside the window, below the sticky top bar: the page moved to
    it. Before the fix it was the region's last element and the page did not move."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 620})
            b.go(srv.url("/v2/settings/installation?tab=platforms"))
            b.wait_for(PLATFORMS_SETTLED, 20)
            before = b.js(PLATFORMS_JS)
            # A refusal first (a slug no platform has): it is drawn at the top of the
            # region, and the page is brought there, where the person can read it.
            b.type("#card-platform-map input[name=new_slug]", "Not A Slug")
            b.click("#card-platform-map tbody tr:last-child button[type=submit]")
            b.wait_for("return !!document.querySelector('#install-platforms > .notice-danger')",
                       30)
            b.wait_for(PLATFORMS_SETTLED, 20)
            b.wait_for("var r = document.querySelector('#install-platforms > .notice-danger')"
                       ".getBoundingClientRect(); return r.top >= 0 && r.top < 200", 10)
            refused = b.js("var n = document.querySelector('#install-platforms > "
                           ".notice-danger'); return {top: Math.round("
                           "n.getBoundingClientRect().top), words: n.textContent}")
            # Then the operator's own add: a Linux host's platform, read only, no dialect.
            b.js("var f = document.querySelector('#card-platform-map form');"
                 "f.querySelector('[name=new_driver]').value = 'linux';"
                 "f.querySelector('[name=new_dialect]').value = ''; return 1")
            b.type("#card-platform-map input[name=new_slug]", "linux")
            b.click("#card-platform-map tbody tr:last-child button[type=submit]")
            b.wait_for("return !!document.querySelector('#card-platforms-preview')", 30)
            b.wait_for(PLATFORMS_SETTLED, 20)
            b.wait_for("var r = document.querySelector('#card-platforms-preview')"
                       ".getBoundingClientRect(); return r.top >= 0 && r.top < 200", 10)
            after = b.js(PLATFORMS_JS)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert not before["drawn"] and before["scrolled"] == 0
    assert "Not previewed" in refused["words"] and 56 <= refused["top"] < 200, refused
    assert after["drawn"] and after["before_roles"], after
    assert "what it changes" in after["words"]
    # Its top is inside the window, clear of the 56 px top bar, and the page moved to put it
    # there (the Platform map card alone is taller than this window).
    assert 56 <= after["top"] < after["height"] / 2, after
    assert after["scrolled"] > 0, after


def test_record_stores_at_phone_width_is_a_block_per_store_inside_its_card(networks):  # noqa: F811
    """C1703 (a 390 px shot: each store's name and last check wrapped a few letters to a line,
    and "How does moving a store work?" ran past the card's right edge): in a real browser at
    Firefox's narrowest window (488 px, under the 700 px breakpoint) each store's row is a
    block, Where and Last check each under its column's name, and nothing in the card is wider
    than the card."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A

    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 488, "height": 900})
            b.go(srv.url("/v2/settings/installation?tab=connections"))
            b.wait_for("return !!document.querySelector('#records-stores tbody tr')", 20)
            # Pressed as a store's move announces it (`records`): the card draws itself
            # again, and the redrawn card is the one measured.
            from tests.test_swaps_in_a_browser import MARK_REDRAW, redrawn
            b.js(MARK_REDRAW, "records-stores")
            b.js("document.body.dispatchEvent(new CustomEvent('nmas:records')); return 1")
            b.wait_for("return " + redrawn("records-stores"), 20)
            got = b.js("var c = document.querySelector('#records-stores');"
                       "var rows = c.querySelectorAll('tbody tr');"
                       "var wide = Array.prototype.filter.call(c.querySelectorAll('*'),"
                       " function (e) { var r = e.getBoundingClientRect();"
                       "   return r.width > 0 && r.right > c.getBoundingClientRect().right + 1; });"
                       "return {inner: window.innerWidth, rows: rows.length,"
                       " blocks: Array.prototype.filter.call(rows, function (r) {"
                       "   return getComputedStyle(r).display === 'block'; }).length,"
                       " where: c.querySelectorAll('tbody td[data-l=Where]').length,"
                       " checked: c.querySelectorAll('tbody td[data-l=\"Last check\"]').length,"
                       " wide: wide.slice(0, 3).map(function (e) {"
                       "   return e.tagName + '.' + e.className; })}")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert got["inner"] < 700 and got["rows"] >= 1, got
    assert got["blocks"] == got["rows"] == got["where"] == got["checked"], got
    assert got["wide"] == [], got


def test_c2610_record_stores_at_1280_holds_each_store_s_words_a_few_to_a_line(networks):  # noqa: F811
    """C2610 (the operator's measurement, 2026-11-06: the Store column wrapped one word a line at
    1280 px, a maintenance table squeezed into a configuration card's column): in a real browser
    at 1280, each store's cell holds its words about three to a line, and nothing in the card is
    wider than the card."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the route tests above still run")
    import app as A
    from modules import config

    before = config.load_user_settings()
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
            b.go(srv.url("/v2/settings/installation?tab=connections"))
            b.wait_for("return !!document.querySelector('#records-stores tbody tr')", 20)
            got = b.js("var c = document.querySelector('#records-stores');"
                       "var right = c.getBoundingClientRect().right;"
                       "var cells = Array.prototype.map.call("
                       " c.querySelectorAll('tbody tr > td:first-child'), function (td) {"
                       "  var range = document.createRange(); range.selectNodeContents(td);"
                       "  var tops = {}; Array.prototype.forEach.call(range.getClientRects(),"
                       "   function (r) { if (r.width > 0) { tops[Math.round(r.top)] = 1; } });"
                       "  return {words: td.textContent.trim().split(/\\s+/).length,"
                       "          lines: Object.keys(tops).length,"
                       "          text: td.textContent.trim().slice(0, 40)}; });"
                       "return {inner: window.innerWidth, cells: cells,"
                       " wide: Array.prototype.filter.call(c.querySelectorAll('*'), function (e) {"
                       "   var r = e.getBoundingClientRect(); return r.width > 0 && r.right > right + 1;"
                       " }).slice(0, 3).map(function (e) { return e.tagName + '.' + e.className; })}")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert got["inner"] >= 1200 and len(got["cells"]) >= 10, got
    # A row a store: as many rows as the records database's stores.
    from modules import records_db
    assert len(got["cells"]) == len(records_db.STORES), (got["cells"], records_db.STORES)
    squeezed = [c for c in got["cells"] if c["lines"] * 3 > c["words"] + 2]
    assert squeezed == [], ("a store's words about three to a line", squeezed)
    assert got["wide"] == [], got
    assert config.load_user_settings() == before, "the page is a read: no setting written"


class TestNoTextSendsAPersonToTodaysSettings:
    """C617 (2026-10-09): nine texts sent a person to today's Settings > Integrations for
    NetBox, Proxmox and Grafana; each now names its v2 place (installation_settings.
    settings_place). The class is held, not the nine: no string in modules/ or routes/ says it.
    Today's own templates and scripts are not scanned: they leave at cutover."""

    def test_none_in_modules_or_routes(self):
        from pathlib import Path
        from tests import source_index
        paths = [Path(p) for p in source_index.tracked("modules", suffix=".py")
                 + source_index.tracked("routes", suffix=".py", recursive=False)]
        assert len(paths) >= 200, "the population shrank"
        assert _strings_naming_todays_settings(paths) == []

    def test_the_scan_finds_a_planted_one(self, tmp_path):
        planted = tmp_path / "x.py"
        planted.write_text('"""Settings > Integrations in a docstring."""\n'
                           'A = "put it in Settings → Integrations"\nB = "Settings › Default"\n'
                           'C = "check Settings › Integrations › Grafana"\n'
                           'D = "add it in Settings -> Integrations"\n')
        found = [t for _f, t in _strings_naming_todays_settings([planted])]
        assert found == ["put it in Settings → Integrations",
                         "check Settings › Integrations › Grafana",
                         "add it in Settings -> Integrations"], "a docstring is not screen text"


# ── Board F3 (signed off 2026-10-09): the other cards, every setting a control ─────────────


def _kcard(html, name):
    m = re.search(rf'<section class="card set-card[^"]*" id="card-{name}".*?</section>', html,
                  re.S)
    assert m, f"no {name} card"
    import html as html_mod
    return html_mod.unescape(re.sub(r"\s+", " ", m.group(0)))


class _Client:
    """A stand-in integration client: its test_connection's answer, and how often asked."""

    def __init__(self, answer):
        self.answer, self.asked = answer, 0

    def test_connection(self):
        self.asked += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def _card_save(n, name, data):
    """A card's Save as its page sends it: the fields, and what the card drew (R17)."""
    from tests.test_settings_v2 import loaded_of

    _r, card = _get(n, f"/v2/settings/installation/card/{name}")
    return _post(n, f"/v2/settings/installation/card/{name}/save",
                 dict(data, loaded=loaded_of(card)))


def _fake_integration(monkeypatch, answer):
    from modules import integrations

    c = _Client(answer)
    monkeypatch.setattr(integrations, "get_integration", lambda name: c)
    return c


class TestTheCards:
    def test_every_card_is_on_its_tab_and_nothing_links_to_today_s_page(self, networks):
        def body(html):
            m = re.search(r'<div class="tab-body" id="tab-body">(.*)', html, re.S)
            assert m, "no tab body"
            return m.group(1)

        before = _kept(networks)
        _r, conn = _get(networks, "/v2/settings/installation")
        assert _kept(networks) == before, "drawing it wrote a setting"
        for name in ("netbox", "proxmox", "author"):
            _kcard(conn, name)
        assert 'id="records-db"' in conn
        assert 'data-todays-page' not in body(conn) and "today's" not in body(conn)
        # C664: Server's one card is on Connections, no tab of its own; an old link opens
        # Connections. The cards fill the rows, the record stores last, free to grow.
        card = _kcard(conn, "server")
        assert 'name="flask_host"' in card and 'name="flask_port"' in card
        assert "tftp" not in card.lower(), "the TFTP root retired (C616), not drawn"
        assert ">Server</a>" not in conn and 'class="set-cards set-cards-conn"' in conn
        order = [conn.index(s) for s in ('id="records-db"', 'id="card-netbox"',
                                          'id="card-proxmox"', 'id="card-author"',
                                          'id="card-server"', 'id="records-stores"')]
        assert order == sorted(order)
        _r, old = _get(networks, "/v2/settings/installation?tab=server")
        assert 'id="card-server"' in old and 'id="records-db"' in old

    def test_each_field_is_a_control_and_a_token_is_never_drawn(self, networks):
        from modules.secrets_store import set_secret
        set_secret("netbox_token", "nb-token-SECRET-123456")
        set_secret("proxmox_token_secret", "px-secret-SECRET-654321")
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/installation")
        assert _kept(networks) == before, "drawing it wrote a setting"
        nb, px = _kcard(html, "netbox"), _kcard(html, "proxmox")
        for key in ("netbox_url", "netbox_auth_scheme", "netbox_verify_tls"):
            assert f'name="{key}"' in nb
        for key in ("proxmox_url", "proxmox_node", "proxmox_token_expires",
                    "proxmox_verify_tls", "proxmox_backup_vmids", "proxmox_backup_storage"):
            assert f'name="{key}"' in px
        assert "SECRET" not in html and "Replace…" in nb and "Replace…" in px
        assert '<option selected>Bearer</option>' in nb
        # Board F3's order: the token after NetBox's URL and after Proxmox's node.
        assert nb.index('name="netbox_url"') < nb.index("API token") \
            < nb.index('name="netbox_auth_scheme"')
        assert px.index('name="proxmox_node"') < px.index("Replace…") \
            < px.index('name="proxmox_token_expires"')

    def test_save_writes_what_changed_and_records_each_old_and_new_value_masked(self, networks):
        """The operator, 2026-10-27: a change is an admin action recorded with who, when and
        old to new (it recorded the fields' names only before). A card's fields are never
        secrets; a URL's user and password are masked as the value is kept all the same."""
        from modules import installation_settings as I
        from modules.secrets_store import SECRET_KEYS
        from modules.settings_schema import get_setting
        assert not {f["key"] for c in I.CARDS.values() for f in c["fields"]} & set(SECRET_KEYS)
        _r, html = _card_save(networks, "netbox",
                         {"netbox_url": "https://192.0.2.30", "netbox_auth_scheme": "Token"})
        card = _kcard(html, "netbox")
        assert "Saved" in card and "Token sent as Bearer → Token" in card
        assert get_setting("netbox_url") == "https://192.0.2.30"
        assert get_setting("netbox_auth_scheme") == "Token"
        assert get_setting("netbox_verify_tls") is False, "a switch not sent is off"
        rec = I.changes(kinds=("card_save",))["rows"][0]
        assert rec["card"] == "netbox" and "netbox_url" in rec["fields"]
        assert {c["key"]: (c["old"], c["new"]) for c in rec["changes"]} == {
            "netbox_auth_scheme": ("Bearer", "Token"), "netbox_url": ("", "https://192.0.2.30"),
            "netbox_verify_tls": (True, False)}
        _r, again = _card_save(networks, "netbox",
                          {"netbox_url": "https://192.0.2.30", "netbox_auth_scheme": "Token"})
        assert "Nothing changed" in _kcard(again, "netbox")
        _card_save(networks, "netbox", {"netbox_url": "https://ops:Planted-Pw-8812@192.0.2.31",
                                        "netbox_auth_scheme": "Token"})
        rec = I.changes(kinds=("card_save",))["rows"][0]
        assert "Planted-Pw-8812" not in json.dumps(rec) and "192.0.2.31" in json.dumps(rec)

    def test_a_field_that_is_not_its_kind_is_refused_naming_it(self, networks):
        from modules.settings_schema import get_setting
        before = get_setting("proxmox_backup_vmids")
        for data, words in (({"proxmox_url": "ftp://x", "proxmox_backup_vmids": "100"},
                             "URL 'ftp://x' is not an http:// or https:// address"),
                            ({"proxmox_url": "", "proxmox_backup_vmids": "100,abc"},
                             "VMs whose backups are checked '100,abc' is not VM ids"),
                            ({"proxmox_url": "", "proxmox_token_expires": "2027-02-30"},
                             "Token expires '2027-02-30' is not a date")):
            r, html = _card_save(networks, "proxmox", data)
            assert r.status_code == 409 and words in _kcard(html, "proxmox"), words
        assert get_setting("proxmox_backup_vmids") == before

    def test_a_refusal_draws_each_field_as_typed_and_never_the_token(self, networks):
        """The operator's walk, 2026-11-07 (the relay card's Relay host redrawn empty): a
        refused Save draws each field as it was typed, the switch as sent too, so it can be
        corrected; what the card drew from the store (`loaded`, R17) and the store stay as
        they were; the token, Replace…'s, is never drawn."""
        from modules.secrets_store import set_secret
        from modules.settings_schema import get_setting
        from tests.test_settings_v2 import loaded_of
        set_secret("proxmox_token_secret", "px-secret-SECRET-654321")
        _r, card = _get(networks, "/v2/settings/installation/card/proxmox")
        typed = {"proxmox_url": "https://[2001:db8::40]:8006", "proxmox_node": "pve-b",
                 "proxmox_token_expires": "2027-02-30", "proxmox_verify_tls": "on",
                 "proxmox_backup_vmids": "101,102", "proxmox_backup_storage": "pbs-b"}
        r, html = _post(networks, "/v2/settings/installation/card/proxmox/save",
                        dict(typed, loaded=loaded_of(card)))
        k = _kcard(html, "proxmox")
        assert r.status_code == 409 and "Token expires '2027-02-30' is not a date" in k
        for key, value in typed.items():
            if key == "proxmox_verify_tls":
                assert re.search(rf'name="{key}" type="checkbox" value="on" checked', k), key
            else:
                assert re.search(rf'name="{key}"[^>]* value="{re.escape(value)}"', k), key
        assert loaded_of(html) == loaded_of(card), "what the card drew from the store"
        assert get_setting("proxmox_node") != "pve-b", "nothing written"
        assert "SECRET" not in html

    def test_the_no_change_windows_are_set_on_their_card_and_recorded(self, networks):
        """C2611, C4266: the no-change windows have a screen, a card on Connections after the
        Server's, one line of text the scheduled rotation's windows are read from; a change is
        recorded old to new, and saving them again changes nothing."""
        from modules import change_windows as CW
        from modules import installation_settings as I
        from modules.settings_schema import get_setting
        _r, conn = _get(networks, "/v2/settings/installation")
        card = _kcard(conn, "windows")
        assert "No-change windows" in card and 'name="no_change_windows"' in card
        assert conn.index('id="card-server"') < conn.index('id="card-windows"') \
            < conn.index('id="records-stores"')
        _r, html = _card_save(networks, "windows", {
            "no_change_windows": "1:00-2:00 a backup; 22:00-00:30 a freeze"})
        k = _kcard(html, "windows")
        assert "Saved" in k
        assert get_setting("no_change_windows") == [
            {"start": "01:00", "end": "02:00", "reason": "a backup"},
            {"start": "22:00", "end": "00:30", "reason": "a freeze"}]
        assert CW.windows() == get_setting("no_change_windows"), "the readers' own read"
        assert 'value="01:00-02:00 a backup; 22:00-00:30 a freeze"' in k, "drawn again"
        rec = I.changes(kinds=("card_save",))["rows"][0]
        assert rec["card"] == "windows" and rec["changes"][0]["old"] == []
        assert ("Windows none → 01:00-02:00 a backup; 22:00-00:30 a freeze"
                in k), k
        _r, again = _card_save(networks, "windows", {
            "no_change_windows": "01:00-02:00 a backup; 22:00-00:30 a freeze"})
        assert "Nothing changed" in _kcard(again, "windows")
        _r, cleared = _card_save(networks, "windows", {"no_change_windows": ""})
        assert get_setting("no_change_windows") == [] and "Saved" in _kcard(cleared, "windows")

    def test_a_reason_holding_the_separator_saves_as_the_card_drew_it(self, networks):
        """C4527: a window whose reason holds ``;`` (as a host's one window's did) is drawn as
        its line, and saving that line again changes nothing; splitting on every ``;`` refused
        the card's own line. A ``;`` before the next window's span still separates two."""
        from modules import change_windows as CW
        from modules.settings_schema import get_setting, write_settings
        held = [{"start": "01:00", "end": "02:00", "reason": "the backup; the snapshot too"},
                {"start": "22:00", "end": "23:00", "reason": "a freeze"}]
        write_settings({"no_change_windows": held}, actor="test")
        _r, conn = _get(networks, "/v2/settings/installation")
        line = "01:00-02:00 the backup; the snapshot too; 22:00-23:00 a freeze"
        assert f'value="{line}"' in _kcard(conn, "windows")
        r, again = _card_save(networks, "windows", {"no_change_windows": line})
        assert r.status_code == 200 and "Nothing changed" in _kcard(again, "windows"), again
        assert get_setting("no_change_windows") == held
        assert CW.parse(CW.text(held)) == held
        assert CW.parse("1:00-2:00 a;;3:00-4:00 b;") == [
            {"start": "01:00", "end": "02:00", "reason": "a"},
            {"start": "03:00", "end": "04:00", "reason": "b"}]

    def test_c2614_a_window_in_its_zone_is_saved_drawn_and_held_in_it(self, networks):
        """C2614: the card's line names a window's zone after its span (``in``, an IANA name),
        Save writes it, the card draws it again, and the readers hold the zone's local span;
        ``in UTC`` is a window with no zone, and a reason such as "in the morning" names none."""
        from modules import change_windows as CW
        from modules.settings_schema import get_setting
        line = "02:30-03:30 in America/Denver a backup; 22:00-23:00 in UTC a freeze"
        _r, html = _card_save(networks, "windows", {"no_change_windows": line})
        k = _kcard(html, "windows")
        assert "Saved" in k, k
        assert get_setting("no_change_windows") == [
            {"start": "02:30", "end": "03:30", "reason": "a backup", "zone": "America/Denver"},
            {"start": "22:00", "end": "23:00", "reason": "a freeze"}]
        drawn = "02:30-03:30 in America/Denver a backup; 22:00-23:00 a freeze"
        assert f'value="{drawn}"' in k, "drawn again with its zone"
        _r, again = _card_save(networks, "windows", {"no_change_windows": drawn})
        assert "Nothing changed" in _kcard(again, "windows")
        winter = 1797327000.0                    # 2026-12-15T09:30:00Z, 02:30 MST
        assert CW.holding(winter) == get_setting("no_change_windows")[0]
        assert CW.parse("01:00-02:00 in the morning") == [
            {"start": "01:00", "end": "02:00", "reason": "in the morning"}]

    @pytest.mark.parametrize("line, words", [
        ("01:00-02:00 in Mars/Olympus_Mons a backup",
         "Mars/Olympus_Mons is no zone this host knows"),
        ("01:00 to nothing", "'01:00 to nothing' is not HH:MM-HH:MM then its reason"),
        ("25:00-26:00 x", "25:00 is not a time of day"),
        ("04:00-04:00 a backup", "its start is its end, so it would hold nothing"),
        ("01:00-02:00 " + "x" * 201, "its reason is 201 characters, at most 200")])
    def test_a_window_that_is_not_one_is_refused_naming_it(self, networks, line, words):
        from modules.settings_schema import get_setting
        r, html = _card_save(networks, "windows", {"no_change_windows": line})
        k = _kcard(html, "windows")
        assert r.status_code == 409 and words in k, k
        assert get_setting("no_change_windows") == [], "nothing written"

    def test_a_credential_mercury_does_not_hold_is_declared_and_warned_of(self, networks):
        """C1496: a name and a day on their own card; the hourly reader judges each as it does
        the credentials Mercury holds, and Needs attention's row says where to renew it and
        where its new date goes."""
        import time
        from modules import attention
        from modules.readers import credential_health as CH
        from modules.settings_schema import get_setting

        def day(n):
            return time.strftime("%Y-%m-%d", time.gmtime(time.time() + n * 86400))
        line = (f"{day(5)} build  token @ the code host; then its page; {day(20)} mail relay "
                f"certificate; {day(200)} backup key")
        _r, html = _card_save(networks, "others", {"other_credentials": line})
        assert "Saved" in _kcard(html, "others")
        held = get_setting("other_credentials")
        assert held == line.replace("build  token", "build token")
        _r, again = _card_save(networks, "others", {"other_credentials": held})
        assert "Nothing changed" in _kcard(again, "others")
        got = {c["id"]: c for c in CH.others(time.time())}
        assert {k: c["state"] for k, c in got.items()} == {
            "other:build token": "danger", "other:mail relay certificate": "warning",
            "other:backup key": "ok"}
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        rows = attention.credential_health_source({"state": "ok", "doc": {"last_good": {
            "value_at": at, "value": {"credentials": list(got.values()), "errors": []}}}})["rows"]
        assert [(r["level"], r["what"].split(" (")[0]) for r in rows] == [
            ("danger", "build token"), ("warning", "mail relay certificate")]
        assert rows[0]["action"]["label"] == (
            "Renew it at the code host; then its page; put the new value in what uses it, and "
            "its new date in Settings › Installation › Connections, Other credentials")
        assert CH.others in CH.SOURCES, "the reader asks for them"
        _card_save(networks, "others", {"other_credentials": ""})
        assert CH.others(time.time()) == []

    @pytest.mark.parametrize("line, words", [
        ("soon build token", "'soon build token' is not YYYY-MM-DD then a name"),
        ("2030-02-30 build token", "2030-02-30 is not a day in the calendar"),
        ("2030-01-31 a; 2030-02-28 A", "'A' is named twice"),
        ("2030-01-31 " + "x" * 81, "its name is 81 characters (at most 80)")])
    def test_a_declared_credential_that_is_not_one_is_refused(self, networks, line, words):
        from modules.settings_schema import get_setting
        r, html = _card_save(networks, "others", {"other_credentials": line})
        k = _kcard(html, "others")
        assert r.status_code == 409 and words in k, k
        assert get_setting("other_credentials") == "", "nothing written"

    def test_what_reads_as_a_credential_s_value_is_refused_and_never_drawn_back(self, networks):
        """The card holds names and days: a value pasted there is not stored, recorded, logged
        or drawn again."""
        from modules import installation_settings as I
        from modules.settings_schema import get_setting
        planted = "abcd1234efgh5678ijkl9012"
        r, html = _card_save(networks, "others", {
            "other_credentials": f"2030-01-31 build token {planted}"})
        assert r.status_code == 409 and planted not in html
        assert "reads as the credential" in _kcard(html, "others")
        assert get_setting("other_credentials") == ""
        assert planted not in str(I.changes(kinds=("card_save",)))

    def test_the_server_s_bind_and_port_wait_for_a_restart_and_say_so(self, networks):
        from modules.settings_schema import get_setting
        _r, html = _card_save(networks, "server",
                         {"flask_host": "127.0.0.1", "flask_port": "5001"})
        card = _kcard(html, "server")
        assert "take effect at the next restart" in card and get_setting("flask_port") == 5001
        r, html = _card_save(networks, "server",
                        {"flask_host": "127.0.0.1", "flask_port": "70000"})
        assert r.status_code == 409 and "is not a port number" in html

    def test_test_asks_now_and_draws_the_answer_or_the_service_s_words(self, networks,
                                                                        monkeypatch):
        c = _fake_integration(monkeypatch, {"ok": True, "message": "NetBox 4.1.2"})
        _r, html = _post(networks, "/v2/settings/installation/card/netbox/test")
        assert c.asked == 1 and "Test passed" in html and "NetBox 4.1.2" in html
        _fake_integration(monkeypatch, {"ok": False, "error": "401: Invalid token"})
        _r, html = _post(networks, "/v2/settings/installation/card/netbox/test")
        assert "Test failed" in html and "401: Invalid token" in html
        _fake_integration(monkeypatch, RuntimeError("boom"))
        _r, html = _post(networks, "/v2/settings/installation/card/proxmox/test")
        assert "the test raised RuntimeError: boom" in html
        r, _html = _post(networks, "/v2/settings/installation/card/author/test")
        assert r.status_code == 409, "a card with no service has no Test"

    def test_replace_stores_records_and_tests_never_drawing_the_token(self, networks,
                                                                       monkeypatch):
        from modules import installation_settings as I
        from modules.secrets_store import get_secret
        from modules.settings_schema import get_setting
        c = _fake_integration(monkeypatch, {"ok": True, "message": "Proxmox VE 8.2"})
        _r, form = _get(networks, "/v2/settings/installation/card/proxmox/replace")
        assert 'name="proxmox_token_id"' in form and 'name="proxmox_token_secret"' in form
        _r, html = _post(networks, "/v2/settings/installation/card/proxmox/replace",
                         {"proxmox_token_id": "nmas@pve!backup",
                          "proxmox_token_secret": "uuid-SECRET-0000"})
        assert "Token secret replaced" in html and "Test passed" in html and c.asked == 1
        assert "uuid-SECRET-0000" not in html
        assert get_secret("proxmox_token_secret") == "uuid-SECRET-0000"
        assert get_setting("proxmox_token_id") == "nmas@pve!backup"
        rec = I.changes(kinds=("card_replace",))["rows"][0]
        assert rec["fields"] == ["proxmox_token_id", "proxmox_token_secret"]
        assert "uuid-SECRET" not in json.dumps(rec)
        r, html = _post(networks, "/v2/settings/installation/card/proxmox/replace",
                        {"proxmox_token_id": "nobody", "proxmox_token_secret": "x"})
        assert r.status_code == 409 and "is not a Proxmox token id" in html
        assert get_secret("proxmox_token_secret") == "uuid-SECRET-0000", "nothing replaced"

    def test_turn_off_writes_it_off_records_who_and_never_turns_it_on(self, networks):
        from modules import installation_settings as I
        from modules.settings_schema import get_setting, write_settings
        write_settings({"netbox_allow_writes": True}, actor="test")
        _r, html = _get(networks, "/v2/settings/installation")
        nb = _kcard(html, "netbox")
        assert "Turn off" in nb
        assert "turned on by confirming an authorised NetBox write, never from this card" in nb
        _r, html = _post(networks, "/v2/settings/installation/netbox/writes-off")
        nb = _kcard(html, "netbox")
        assert get_setting("netbox_allow_writes") is False
        assert "NetBox writes turned off" in nb and "Turn off</span>" not in nb
        assert I.changes(kinds=("netbox_writes_off",))["rows"][0]["fields"] == [
            "netbox_allow_writes"]
        _r, html = _post(networks, "/v2/settings/installation/netbox/writes-off")
        assert "Already off" in html
        _r, html = _card_save(networks, "netbox",
                         {"netbox_url": "https://192.0.2.30", "netbox_auth_scheme": "Bearer",
                          "netbox_allow_writes": "on"})
        assert get_setting("netbox_allow_writes") is False, "Save never arms writes"

    def test_the_ai_tab_left_with_the_ai_family(self, networks):
        """Board F4's AI and workflow tab (decisions C and D) left with the AI family (D15,
        2026-10-14): no assistant or agent card and no "AI and workflow". The premise that no
        AI tab exists changed on 2026-10-27: board AI3 (signed off under the Phase 7 mode,
        docs/STANDING_APPROVAL_LOG.md "Boards AI1 to AI5", decision 1) brings `?tab=ai` back as
        Settings › AI, each network's background AI features (tests/test_settings_ai_v2.py).
        Premise corrected (a61bb071, the operator 2026-11-16: "hide it via a setting (Settings >
        AI, "Assistant" on/off, default off for now)"): the tab holds the Assistant's one switch,
        its card the on/off only, and still no agent card."""
        from modules import installation_settings as I
        assert dict(I.TABS)["ai"] == "AI" and "ai" in I.BUILT_TABS
        before = _kept(networks)
        _r, html = _get(networks, "/v2/settings/installation?tab=ai")
        assert _kept(networks) == before, "drawing it wrote a setting"
        card = html[html.index('id="card-assistant"'):]
        card = card[:card.index("</section>")]
        assert "/v2/settings/installation/card/assistant/save" in card, card
        assert '"ai_assistant_on"' in card and 'id="card-agent"' not in html
        assert 'id="ai-bg"' in html and 'id="card-netbox"' not in html, "the AI tab, not another"
        assert "AI and workflow" not in html

    def test_the_assistant_card_s_save_turns_it_on_and_off(self, networks):
        """docs/FAST_LANE_DEBT.md's "The Assistant behind a setting" (a61bb071) owed "the card's
        save": the Assistant card's Save, pressed as its page sends it, stores the switch and
        every page then draws the Assistant as the store says (`installation_settings
        .assistant_on`); off again, it is refused."""
        from modules import installation_settings as I
        from modules.settings_schema import get_setting
        assert I.assistant_on() is False, "off by default"
        r, _html = _card_save(networks, "assistant", {"ai_assistant_on": "on"})
        assert r.status_code == 200, _html[:300]
        assert get_setting("ai_assistant_on") is True and I.assistant_on() is True
        r, _html = _card_save(networks, "assistant", {})
        assert r.status_code == 200 and get_setting("ai_assistant_on") is False
        assert networks["client"].get("/v2/assistant/panel").status_code == 409

    def test_the_read_only_account_card_turns_ping_and_traceroute_on_and_off(self, networks):
        """C3512: "Let the read-only account ping and traceroute" was set only in the settings
        file. The AI tab's Read-only account card draws its one switch, saying what turning it
        on removes from every account; its Save, pressed as its page sends it, stores it, and
        the AI's reads and the account's lines read it (`router_reads.ping_traceroute_on`)."""
        from modules.ai import router_reads
        from modules.settings_schema import get_setting
        _r, html = _get(networks, "/v2/settings/installation?tab=ai")
        card = html[html.index('id="card-read_account"'):]
        card = card[:card.index("</section>")]
        assert "/v2/settings/installation/card/read_account/save" in card, card
        assert '"ai_read_account_ping_traceroute"' in card and router_reads.PING_CHOICE in card
        assert "removes ping and traceroute from levels 0 to 2 for every account" in card
        assert router_reads.ping_traceroute_on() is False, "off by default"
        r, _html = _card_save(networks, "read_account", {"ai_read_account_ping_traceroute": "on"})
        assert r.status_code == 200, _html[:300]
        assert get_setting("ai_read_account_ping_traceroute") is True
        assert router_reads.ping_traceroute_on() is True
        r, _html = _card_save(networks, "read_account", {})
        assert r.status_code == 200 and router_reads.ping_traceroute_on() is False

    def test_settings_place_names_the_v2_card(self):
        from modules import installation_settings as I
        assert I.settings_place("netbox", "NetBox") == (
            "Settings › Installation › Connections, NetBox connection")
        assert I.settings_place("proxmox", "Proxmox VE") == (
            "Settings › Installation › Connections, Proxmox")
        assert I.settings_place("grafana", "Grafana") == (
            "Settings › Default, the Grafana card (or the network's own)")

    def test_c2156_a_card_on_another_tab_is_named_on_its_tab(self, monkeypatch):
        """C2156: the place names the card's own tab, never Connections for every card."""
        from modules import installation_settings as I
        card = dict(next(c for c in I.CARDS.values() if c["integration"] == "proxmox"),
                    tab="notifications")
        monkeypatch.setitem(I.CARDS, "proxmox", card)
        assert I.settings_place("proxmox", "Proxmox VE") == (
            f"Settings › Installation › {dict(I.TABS)['notifications']}, Proxmox")

    def test_an_unknown_card_is_a_404_naming_the_cards(self, networks):
        before = _kept(networks)
        r, html = _get(networks, "/v2/settings/installation/card/tftp")
        assert _kept(networks) == before, "drawing it wrote a setting"
        assert r.status_code == 404 and "netbox, proxmox, author, server" in html


def test_the_labels_made_from_keys_read_in_words():
    """C2820's survey, item 26: an Installation card's field is labelled by what it does,
    never by its key's abbreviation ("Verify TLS", "Bind", "Auth scheme", "Backup VMs"); the
    setting's description says the rest."""
    from modules import installation_settings as I

    label = {f["key"]: f["label"] for c in I.CARDS.values() for f in c["fields"]}
    assert label["netbox_verify_tls"] == label["proxmox_verify_tls"] == "Check the certificate"
    assert label["netbox_auth_scheme"] == "Token sent as"
    assert label["proxmox_backup_vmids"] == "VMs whose backups are checked"
    assert label["flask_host"] == "Listen address"
    assert not set(label.values()) & {"Verify TLS", "Bind", "Auth scheme", "Backup VMs"}


class TestTheRecordIsLocked:
    """C1328: the installation's settings record appended with `O_APPEND` and no lock, while
    every line store appends under its file's cross-process lock: the protection counts only
    across processes. It appends through `records_migrate.file_append` now, the line written
    while the file's `PathLock` is held, owner-only."""

    def test_the_line_is_written_under_the_files_lock(self, networks, monkeypatch):
        import os
        import stat

        from modules import filestore
        from modules import installation_settings as IS

        path = str(networks["dir"] / "settings_record.jsonl")
        seen = []

        class Watching:
            def __init__(self, p, *a, **k):
                self.p = p

            def __enter__(self):
                seen.append(("enter", self.p, os.path.exists(self.p)))
                return self

            def __exit__(self, *exc):
                seen.append(("exit", self.p, len(_record(networks))))
                return False

        monkeypatch.setattr(filestore, "PathLock", Watching)
        got = IS._record({"kind": "records_db", "actor": "ops@example.com"})
        assert got["recorded"] is True
        assert seen == [("enter", path, False), ("exit", path, 1)], \
            "nothing written before the lock, the line written before it is let go"
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
        (row,) = _record(networks)
        assert (row["kind"], row["actor"], row["scope"]) == (
            "records_db", "ops@example.com", "installation")
