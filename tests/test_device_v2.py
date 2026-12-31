"""The redesign's device page (the spike, NSOT_GUI_BRIEF 9b), Overview and
Monitoring, through the real app with real captures:

- the dashboard model is `rcn-lab1-snmp` as Grafana returned it (the panel
  FILTERING fixture: the ORIGINAL device dashboard, not this lab's, which is
  `nmas-device`; see TestTheLabsDeviceDashboard), stored by the
  REAL `grafana_dashboards.read()` over a fake client serving the capture;
- the panel answers are real `api/ds/query` answers (`tests/fixtures/grafana/
  dsquery/`): throughput for r3 by its address, the interface-state table,
  and C232's empty answer for `device="r3"`;
- the golden is r2's real config, committed through `save_golden()`.

Every page and fragment carries the strict policy and no inline script or
style; each Monitoring state is drawn in its own words; only panels whose
queries select the device are drawn, and the rest are listed with why; a
panel's query is the dashboard's, never the browser's; the shipped scripts'
pure helpers are executed in duktape.
"""

import html as html_mod
import json
import os
import re
import time

import dukpy
import pytest

from tests.test_intent_match import R2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "grafana")


def _fixture(*parts):
    with open(os.path.join(FIX, *parts), encoding="utf-8") as fh:
        return json.load(fh)


class _Resp:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


class FakeGrafana:
    """Serves the captured search, the three captured models (`rcn-lab1-snmp`,
    the panel-FILTERING fixture; `rcn-lab-overview`, this lab's FLEET dashboard;
    `nmas-device`, its DEVICE dashboard; every
    other dashboard a minimal model with no device variable), the captured
    data sources, the label values it is told, and query answers by panel."""

    def __init__(self, label_values=None, answers=None, fail_query=""):
        self.label_values = label_values if label_values is not None else ["r1", "r3"]
        self.answers = answers or {}
        self.fail_query = fail_query
        self.queries = []
        self.gets = []
        # Rule 11: a dashboard Grafana holds that the STORED list predates
        # (the operator's import of nmas-device), and Grafana unreachable.
        self.extra = {}
        self.dashboards_down = False
        self.unanswered = set()             # UIDs whose own read fails (the listing answers)
        # Dashboards imported after the search capture (2026-09-29): nmas-device.
        self.more_search = []

    def _get(self, path, **params):
        self.gets.append((path, params))
        if path == "api/search":
            return {"ok": True, "response": _Resp(_fixture("dashboards", "search.json") + self.more_search)}
        if path.startswith("api/dashboards/uid/"):
            uid = path.rsplit("/", 1)[-1]
            if self.dashboards_down or uid in self.unanswered:
                return {"ok": False, "error": "Could not connect to the Grafana URL"}
            titles = {d["uid"]: d["title"] for d in _fixture("dashboards", "search.json")}
            if uid in self.extra:
                model = self.extra[uid]
            elif uid in ("rcn-lab1-snmp", "rcn-lab-overview", "nmas-device"):
                model = _fixture("dashboards", f"{uid}.json")
            elif uid in titles:
                model = {"title": titles[uid], "panels": [], "templating": {"list": []}}
            else:
                return {"ok": False, "error": "HTTP 404", "status": 404}          # as Grafana answers
            return {"ok": True, "response": _Resp({"dashboard": model})}
        if path == "api/frontend/settings":
            ds = _fixture("dashboards", "datasources.json")
            return {"ok": True, "response": _Resp({
                "defaultDatasource": next(d["name"] for d in ds if d["is_default"]),
                "datasources": {d["name"]: {"uid": d["uid"], "type": d["type"]} for d in ds}})}
        if "/api/v1/label/" in path:
            return {"ok": True, "response": _Resp({"status": "success", "data": self.label_values})}
        return {"ok": False, "error": f"unexpected {path}"}

    def query(self, body):
        self.queries.append(body)
        if self.fail_query:
            return {"ok": False, "error": self.fail_query}
        expr = body["queries"][0]["expr"]
        for needle, answer in self.answers.items():
            if needle in expr:
                return {"ok": True, "body": answer}
        return {"ok": True, "body": {"results": {}}}


def _store(name, value, at="2026-09-30T10:00:00Z"):
    from modules import reader_job

    path = reader_job.store_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"last_good": {"value": value, "value_at": at}}, fh)


def _unstore(name):
    """*name*'s stored value removed, with the locks a reader's own run leaves beside it."""
    from modules import reader_job

    for suffix in ("", ".lock", ".run.lock"):
        try:
            os.remove(reader_job.store_path(name) + suffix)
        except FileNotFoundError:
            pass


# The panel-FILTERING fixture, not this lab's device dashboard (CLAUDE.md, "Standing
# facts"): `rcn-lab1-snmp` was the ORIGINAL device dashboard, and its real model
# selects the device in 4 of its 8 panels, the contrast these tests are about.
# This lab's device dashboard is `nmas-device` (TestTheLabsDeviceDashboard).
FILTERING_FIXTURE = "rcn-lab1-snmp"
SETTINGS = {"grafana_device_dashboard_uid": FILTERING_FIXTURE, "grafana_device_variable": "device",
            "grafana_device_variable_value": "hostname",
            "nsot_git_author_name": "NMAS", "nsot_git_author_email": "nmas@localhost"}


@pytest.fixture
def lab(tmp_path, monkeypatch):
    """The real app; a list 'Lab' holding r3 (with r2's real config as its
    committed golden) and r9 (nothing committed); the dashboards stored by the
    real reader over the fake client."""
    yield from lab_setup(tmp_path, monkeypatch)


def lab_setup(tmp_path, monkeypatch):
    """`lab`'s body, a plain generator, so a module-scoped user (tests/interface_pages.py)
    builds the same lab with its own MonkeyPatch and folder."""
    import app as A
    from modules import device_page
    from modules.nsot.repo import GoldenItem, save_golden
    from modules.readers import grafana_dashboards

    list_dir = tmp_path / "lab"
    os.makedirs(list_dir / "config_repo", exist_ok=True)
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(list_dir))
    # The lists folder is this one, so the resolver that only asks (`config.list_data_path`)
    # names Lab's folder too: with only the creating one patched, a store written through one
    # was read through the other (C1280: source_config saved here and loaded the store's own
    # lists/lab).
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path))
    monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
    # Registered, as an installation's active list is: a page's address names it (P.8 step 8),
    # and a read naming a list nobody registered is refused (list_param).
    registry = tmp_path / "device_lists.json"
    registry.write_text(json.dumps({"current_list": "Lab", "lists": {"Lab": "lab"}}),
                        encoding="utf-8")
    monkeypatch.setattr("modules.device.DEVICE_LISTS_CONFIG", str(registry))
    # The modules that bound the accessor when imported, which a walk over the registry's
    # lists reaches (`modules.device.get_device_lists`).
    for bound in ("modules.device", "modules.inventory", "modules.inventory.source_config"):
        monkeypatch.setattr(f"{bound}.get_list_data_dir", lambda name: str(list_dir))
    monkeypatch.setattr("modules.nsot.hooks.run_post_commit", lambda ctx: None)
    settings = dict(SETTINGS)
    # As the product reads a setting: the stored value, else the schema's declared default,
    # else the caller's (C1985: answering the caller's default for every unlisted key read
    # "unset" where the product reads the declared default).
    from modules.settings_schema import DEFAULTS
    monkeypatch.setattr("modules.settings_schema.get_setting",
                        lambda key, default=None: settings[key] if key in settings
                        else DEFAULTS.get(key, default))
    devices = [{"hostname": "r3", "ip": "10.255.1.13", "device_type": "cisco_xe", "username": "nmas"},
               {"hostname": "r9", "ip": "192.0.2.9", "device_type": "cisco_ios", "username": "nmas"}]
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [dict(d) for d in devices])
    save_golden("Lab", [GoldenItem("r3", open(R2, encoding="utf-8").read(), "10.255.1.13",
                                   platform="cisco_iosxe")],
                source="capture", actor="operator@example.com", allow_new=True, baseline=False)
    fake = FakeGrafana(answers={
        "rate(ifHCInOctets": _fixture("dsquery", "throughput.json")["answer"],
        "ifOperStatus": _fixture("dsquery", "state.json")["answer"]})
    monkeypatch.setattr("modules.integrations.grafana.GrafanaIntegration", lambda *a, **k: fake)
    device_page._VALUES_CACHE.clear()
    _store("grafana-dashboards", grafana_dashboards.read(fake))
    _store("reachability", {"devices": {"10.255.1.13": {
        "answering": True, "since": "2026-09-30T08:00:00Z", "checked_at": "2026-09-30T10:00:00Z",
        "last_result": "answered"}}})
    hold_overview()
    hold_checks()
    yield {"client": A.app.test_client(), "fake": fake, "settings": settings,
           "repo": str(list_dir / "config_repo")}
    for name in ("grafana-dashboards", "reachability", "freshness", "grafana-alerts", "integrations",
                 "device-overview", "device-folds"):
        _unstore(name)


def hold_checks():
    """The device-folds reader run once over the lab as it stands, as its schedule or a
    commit's wake would (C3166: a device's Performance tab draws the checks that reader holds);
    a test that changes the dashboards, the settings or Grafana's answers after the lab is
    built calls it again before its tab load."""
    from modules import device_page, reader_job
    from modules.readers import device_folds
    device_page._VALUES_CACHE.clear()
    return reader_job.run_once(device_folds.READER, announce=None)


def hold_overview():
    """The device-overview reader run once over the lab as it stands, as its schedule or a
    commit's wake would (C3166: a device's Overview draws what that reader holds); a test
    that changes the repository after the lab is built calls it again before its page load."""
    from modules import reader_job
    from modules.readers import device_overview
    return reader_job.run_once(device_overview.READER, announce=None)

def own_fleet(lab, uid):
    """Lab's OWN fleet dashboard: a network never inherits Default's (C2324), so it is set in
    Lab's settings, with the rest of the dashboards group as the installation's, which setting
    one key of the group makes Lab's own."""
    from modules import list_settings as L
    from modules.settings_scope import group_keys

    rest = {k: lab["settings"][k] for k in group_keys("grafana_roles") if k in lab["settings"]}
    assert L.write("Lab", dict(rest, grafana_fleet_dashboard_uid=uid))["ok"] is True


def _get(lab, url):
    r = lab["client"].get(url)
    return r, r.get_data(as_text=True)


def _get_json(lab, url):
    r = lab["client"].get(url)
    return r.status_code, r.get_json()


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def _with_nmas_device(lab):
    """This lab's DEVICE dashboard: `nmas-device`'s model as Grafana returned it
    on 2026-10-01 (read-only), listed by the search and stored by the real reader."""
    from modules.readers import grafana_dashboards

    lab["fake"].more_search = [{"type": "dash-db", "uid": "nmas-device", "title": "NMAS device"}]
    _store("grafana-dashboards", grafana_dashboards.read(lab["fake"]))
    lab["settings"]["grafana_device_dashboard_uid"] = "nmas-device"


def _reread_dashboards(lab):
    """The dashboards reader's run after a setting changed (its "settings" wake): what it
    stores is what the Monitoring pages draw (C3166)."""
    from modules.readers import grafana_dashboards

    _store("grafana-dashboards", grafana_dashboards.read(lab["fake"]))


def _dashboard_gets(lab):
    """The dashboard reads Grafana was sent since the fake's log was last cleared."""
    return [p for p, _q in lab["fake"].gets if p.startswith("api/dashboards/")]


def _asked(lab):
    """What Grafana has been sent so far, by the fake's own log: (reads, queries). A page or
    fragment drawn from what the readers hold (C3166) leaves both where they were."""
    return len(lab["fake"].gets), len(lab["fake"].queries)


def test_the_lab_reads_an_unlisted_setting_as_the_product_does(lab):
    """C1985: a setting the lab does not list reads as its schema default, as
    `settings_schema.get_setting` reads it, never None; a listed one reads its value."""
    from modules import settings_schema as S

    key = next(k for k, v in S.DEFAULTS.items() if k not in SETTINGS and v not in (None, ""))
    assert S.get_setting(key) == S.DEFAULTS[key]
    assert S.get_setting(key, "caller's") == S.DEFAULTS[key]
    assert S.get_setting("no_such_setting", "caller's") == "caller's"
    assert S.get_setting("grafana_device_variable") == "device"


def test_c1280_the_lab_s_list_folder_is_one_folder_to_a_writer_and_a_reader(lab):
    """C1280: a store written through the resolver that creates a list's folder is read back
    through the one that only asks: the source config saved for Lab loads as saved, from the
    folder the lab's goldens are in."""
    from modules import config
    from modules.inventory import source_config

    assert source_config.load("Lab")["source"] == "local"
    source_config.save("Lab", {"source": "netbox"})
    assert source_config.load("Lab")["source"] == "netbox"
    assert config.list_data_path("Lab") == os.path.dirname(lab["repo"])


class TestTheLabsDeviceDashboard:
    """The DEVICE role's real dashboard (CLAUDE.md, "Standing facts"): every one
    of nmas-device's 27 panels selects the device, so the device page draws
    them all and leaves none out, unlike the filtering fixture's 4 of 8."""

    def test_every_panel_is_drawn_or_folded_and_none_left_out(self, lab):
        _with_nmas_device(lab)
        _r, html = _get(lab, "/v2/device/r3/monitoring")
        drawn = re.findall(r'data-panel-src="/v2/device/r3/panel/nmas-device/(\d+)', html)
        model = _fixture("dashboards", "nmas-device.json")
        ids = {p["id"] for p in model["panels"] if p["type"] != "row"}
        assert len(ids) == 27 and set(map(int, drawn)) <= ids and len(drawn) >= 20
        folded = len(ids) - len(drawn)
        assert "left out" not in _text(html)
        assert folded == 0 or re.search(rf"\b{folded} panel", _text(html)), "a missing panel must be a stated fold"
        assert "Grafana draws it, this page does not" not in html      # every panel is native

    def test_a_panel_reads_the_device_through_its_own_query(self, lab):
        _with_nmas_device(lab)
        _r, html = _get(lab, "/v2/device/r3/monitoring")
        src = re.findall(r'data-panel-src="([^"]+)"', html)[0].replace("&amp;", "&")
        code, body = _get_json(lab, src)
        assert code == 200 and "read_at" in body
        assert any("r3" in q["queries"][0]["expr"] for q in lab["fake"].queries)


# ---------------------------------------------------------------- the policy

class TestThePolicyIsStrict:
    URLS = ["/v2/device/r3", "/v2/device/r3?tab=monitoring", "/v2/device/r3/overview",
            "/v2/device/r3/monitoring", "/v2/device/r3/status", "/v2/strip", "/v2/device/nope"]

    def test_every_page_and_fragment_carries_the_strict_policy(self, lab):
        from modules import csp

        for url in self.URLS:
            r, _ = _get(lab, url)
            assert r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY, url
        assert "'unsafe-inline'" not in csp.STRICT_POLICY and "unsafe-eval" not in csp.STRICT_POLICY

    def test_no_inline_script_or_style_or_handler_is_rendered(self, lab):
        for url in self.URLS:
            before = _asked(lab)
            _, html = _get(lab, url)
            if "monitoring" not in url.split("?")[0]:
                assert _asked(lab) == before, f"{url} asked Grafana as it drew"
            assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), url
            assert not re.search(r"\sstyle=", html), url
            assert not re.search(r"\son[a-z]+=", html), url
            assert "<style" not in html, url

    def test_the_scan_sees_an_inline_style_when_there_is_one(self):
        # The floor: the patterns above find what they are for.
        assert re.search(r"\sstyle=", '<div style="x">') and re.search(r"\son[a-z]+=", '<a onclick="x">')
        assert re.search(r"<script(?![^>]*\bsrc=)[^>]*>", "<script>alert(1)</script>")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", '<script defer src="/a.js"></script>')

    def test_every_script_and_stylesheet_the_page_loads_is_served_by_the_app(self, lab):
        before = _asked(lab)
        _, html = _get(lab, "/v2/device/r3")
        assert _asked(lab) == before, "the page asked Grafana as it drew"
        refs = re.findall(r'(?:src|href)="(/static/[^"?]+)', html)
        assert len(refs) >= 8
        for ref in refs:
            assert os.path.exists(os.path.join(ROOT, ref.lstrip("/"))), ref


# ------------------------------------------------------------------- the page

class TestThePage:
    def test_it_names_the_device_its_status_and_the_built_tabs(self, lab):
        before = _asked(lab)
        r, html = _get(lab, "/v2/device/r3")
        assert _asked(lab) == before, "the page asked Grafana as it drew"
        assert r.status_code == 200
        text = _text(html)
        assert "r3" in text and "Reachable" in text and "10.255.1.13" in text
        assert 'hx-get="/v2/device/r3/overview?list=Lab"' in html and 'hx-get="/v2/device/r3/monitoring?list=Lab"' in html
        # Both tabs pressed (C2364): each answers with its own view.
        r, tab = _get(lab, "/v2/device/r3/overview?list=Lab")
        assert r.status_code == 200 and 'id="overview"' in tab and 'id="monitoring"' not in tab
        r, tab = _get(lab, "/v2/device/r3/monitoring?list=Lab")
        assert r.status_code == 200 and 'id="monitoring"' in tab and 'id="overview"' not in tab
        assert text.count("Not in the spike") == 0          # a title, not text
        # Overview, Intent, History, Logs, NetBox and Neighbours (step 4,
        # 2026-10-01) and Monitoring are built, and Ask the device (C547, 2026-10-08): no
        # tab is drawn disabled.
        tabs = html[html.index('role="tablist"'):html.index('id="tab-body"')]
        assert tabs.count('aria-disabled="true"') == 0
        # Premise corrected (the UX fork's step 7c, board device-header): Ask the device is
        # the command bar at the foot of every view, posting to the Ask card's run.
        assert 'hx-get="/v2/device/r3/ask' not in tabs
        assert 'class="cmd-bar"' in html and 'hx-post="/v2/device/r3/ask?list=Lab"' in html

    def test_the_page_opened_at_monitoring_reads_grafana_once_it_has_drawn(self, lab):
        """C3166: the page opened at its Monitoring tab asks Grafana nothing; its slot asks the
        tab's own route, with the dashboard and range the address chose, once it has drawn."""
        from tests import starting_slot

        before = len(lab["fake"].gets)
        r, html = _get(lab, "/v2/device/r3?tab=monitoring&range=last+3d")
        assert r.status_code == 200 and len(lab["fake"].gets) == before, "the page asked Grafana"
        # The slot carries the tab's own id, as the tab it is swapped for does, so the page's
        # live merge knows the tab as a region it drew (tests/test_live_merge.py).
        assert 'class="monitoring"' not in html and "Reading r3's dashboard from Grafana" in html
        assert starting_slot.url(html, "monitoring") == \
            "/v2/device/r3/monitoring?range=last+3d&list=Lab"
        page = starting_slot.drawn(lab["client"], html, "monitoring")
        assert 'class="monitoring" id="monitoring"' in page and starting_slot.slot(
            page, "monitoring") is None
        srcs = re.findall(r'data-panel-src="([^"]+)"', page)
        assert srcs and all("range=last+3d" in s or "range=last%203d" in s for s in srcs)

    def test_an_unknown_device_is_a_404_naming_it_and_the_list(self, lab):
        before = _asked(lab)
        r, html = _get(lab, "/v2/device/nope")
        assert _asked(lab) == before, "an unknown device's page asked Grafana"
        assert r.status_code == 404
        assert "no device named 'nope' in the list 'Lab'" in html_mod.unescape(html)

    def test_a_name_is_matched_exactly_never_by_prefix(self, lab):
        before = _asked(lab)
        assert _get(lab, "/v2/device/r")[0].status_code == 404
        assert _asked(lab) == before, "a prefix's page asked Grafana"
        assert _get(lab, "/v2/device/R3")[0].status_code == 200

    def test_the_status_refetches_on_the_reachability_announcement(self, lab):
        before = _asked(lab)
        _, html = _get(lab, "/v2/device/r3/status")
        assert _asked(lab) == before, "the status asked Grafana as it drew"
        # And on a hold ending, an operation's step and a window declared: the planned state
        # (board PS, C2274) moves with each.
        assert ('hx-trigger="nmas:reachability from:body, nmas:device_holds from:body, '
                'nmas:device_progress from:body, nmas:restarts from:body"') in html

    def test_a_held_device_s_status_is_its_operation_linked_to_its_card(self, lab):
        # Board PS (C2274): r3 held by a reload at its wait reads as the reload, amber, never
        # "Reachable" (C3838's words, c4948c2c), and opens r3's page, which reopens the reload's
        # card. Its person by display name (C3838).
        from modules.nsot import device_ops as D
        with D.hold("Lab", "r3", "reload", "ops@example.com"):
            for step in ("read", "window", "reload"):
                D.note(step)
            _, html = _get(lab, "/v2/device/r3/status")
            # Drawing the status reads the hold; it neither ends it nor moves its step.
            assert D.holder("Lab", "r3")["progress"]["step"] == "reload"
        assert '<a class="status-op" href="/v2/device/r3?list=Lab">' in html, html
        assert "Reloading · by ops · step 4 of 6 (wait)" in html
        assert "badge-warn" in html and "Reachable" not in html
        # The control: released, it answers again.
        _, html = _get(lab, "/v2/device/r3/status")
        assert "Reachable" in html and "status-op" not in html

    def test_a_device_the_reader_has_no_row_for_is_not_probed_yet(self, lab):
        from modules import reader_job
        before = open(reader_job.store_path("reachability"), encoding="utf-8").read()
        _, html = _get(lab, "/v2/device/r9/status")
        # The status says what the reader holds: drawing it adds no row for r9.
        assert open(reader_job.store_path("reachability"), encoding="utf-8").read() == before
        assert "Not probed yet" in html and "Reachable" not in html


# --------------------------------------------------------------- Overview

class TestOverview:
    def test_c877_the_page_reads_the_hardware_once(self, lab, monkeypatch):
        """The header and the Overview draw one hardware read (a manifest pass and a committed
        golden read each); the Overview's own route still reads it for itself."""
        from modules import device_page
        real, calls = device_page.hardware, []

        def counted(ref, dev):
            calls.append(dev.get("hostname"))
            return real(ref, dev)
        monkeypatch.setattr(device_page, "hardware", counted)
        r, html = _get(lab, "/v2/device/r3")
        assert r.status_code == 200 and "<strong>Reboot-safe</strong>" in html, "floor"
        assert calls == ["r3"], calls
        calls.clear()
        _get(lab, "/v2/device/r3/overview")
        assert calls == ["r3"], calls

    def test_the_golden_is_its_commit_and_absent_intent_is_said(self, lab):
        from modules.nsot import repo as R

        _, html = _get(lab, "/v2/device/r3/overview")
        sha = R.git(lab["repo"], "log", "-1", "--format=%h", "--", "golden/r3.cfg")[1].strip()
        assert sha and sha in html
        text = _text(html)
        # Board E2a: who recorded it, by display name (the part before the "@").
        assert "capture · operator" in text and "operator@example.com" not in text
        assert "none committed · nothing declares what it should look like" in text

    def test_each_check_is_drawn_and_an_absent_source_is_unknown_never_a_pass(self, lab):
        before = _asked(lab)
        _, html = _get(lab, "/v2/device/r3/overview")
        assert _asked(lab) == before, "the Overview asked Grafana as it drew"
        for name in ("Since last capture", "Reboot-safe", "Alerts"):
            assert f"<strong>{name}</strong>" in html
        # Oxidized freshness was switched off (2026-10-08, reader_job.RETIRED): not drawn.
        assert "<strong>Freshness</strong>" not in html
        assert html.count("check check-ok") == 0
        assert "no drift run recorded for this list" in html

    def test_an_unreadable_startup_check_says_it_will_read_it_again(self, lab, monkeypatch):
        """The 06:03 run (2026-10-01): an unreadable device is not a startup
        config that lacks the credential, and its reason arrives without
        Netmiko's paragraph of advice."""
        from modules.nsot import startup_check

        monkeypatch.setattr(startup_check, "read_results", lambda: {"at": 1.0, "devices": [
            {"list": "Lab", "device": "r3", "state": "unknown", "detail":
             "could not ask: ReadTimeout: \n\nPattern not detected: 'terminal width 511' "
             "in output.\n\nThings you might try to fix this:\n1. Explicitly set ..."}]})
        before = _asked(lab)
        text = _text(_get(lab, "/v2/device/r3/overview")[1])
        assert _asked(lab) == before, "the Overview asked Grafana as it drew"
        assert "the hourly check could not read it" in text
        assert "it reads it again at the next run" in text
        assert "Things you might try" not in text
    def test_a_save_read_back_after_the_hourly_check_answers_reboot_safe(self, monkeypatch):
        """C3713: a Persist that read startup back clean after the hourly check's run answers
        the Reboot-safe row, naming both and their times; an older save, an unverified one or
        another network's leaves the hourly check's answer."""
        import types
        from modules import device_page as DP
        from modules.nsot import credential_rotation as cr
        saves = [{"device": "r3", "state": cr.SAVE_PERSISTED, "at": "2026-11-14T12:00:00Z",
                  "list": "Lab"},
                 {"device": "r3", "state": cr.SAVE_UNVERIFIED, "at": "2026-11-14T13:00:00Z"},
                 {"device": "r3", "state": cr.SAVE_NOT_PERSISTED, "at": "2026-11-14T14:00:00Z",
                  "list": "Another"}]
        monkeypatch.setattr(cr, "rotation_records_as_known", lambda: saves)
        ref = types.SimpleNamespace(name="Lab")
        hourly = {"name": "Reboot-safe", "state": "danger", "at": "2026-11-14T11:06:00Z",
                  "text": "startup does not carry mercury-ro"}
        got = DP._newer_save(ref, "r3", hourly, "2026-11-14T11:06:00Z")
        assert got["state"] == "ok" and got["at"] == "2026-11-14T12:00:00Z", got
        assert got["text"] == (
            "its startup config carries its credential, read back by its save at "
            "2026-11-14T12:00:00Z, after the hourly check's run at 2026-11-14T11:06:00Z "
            "(which said: startup does not carry mercury-ro)")
        assert DP._newer_save(ref, "r3", hourly, "2026-11-14T12:30:00Z") is None, "older"
        assert DP._newer_save(ref, "r1", hourly, "2026-11-14T11:06:00Z") is None

    def test_a_firing_alert_is_danger_and_a_stored_freshness_value_is_not_drawn(self, lab):
        _store("freshness", {"lists": {"Lab": {"devices": [{"device": "r3", "verdict": "unapproved"}]}}})
        _store("grafana-alerts", {"instances": [
            {"kind": "condition", "rule": "Device unreachable", "address": "10.255.1.13"},
            {"kind": "condition", "rule": "Another device's", "device": "r1"}]})
        before = _asked(lab)
        _, html = _get(lab, "/v2/device/r3/overview")
        # The alert drawn is the stored one: Grafana is not asked for its alerts again.
        assert _asked(lab) == before, "the Overview asked Grafana as it drew"
        assert html.count("check check-danger") == 1
        assert "a change nobody approved" not in html and "Device unreachable" in html
        assert "Another device" not in html

    def test_it_refetches_when_a_reader_it_draws_from_announces(self, lab):
        before = _asked(lab)
        _, html = _get(lab, "/v2/device/r3/overview")
        assert _asked(lab) == before, "the Overview asked Grafana as it drew"
        for key in ("reachability", "alerts", "drift"):
            assert f"nmas:{key} from:body" in html


# -------------------------------------------------------------- Monitoring

class TestMonitoringStates:
    def test_the_panels_drawn_are_those_that_select_the_device(self, lab):
        from modules import panels

        _, html = _get(lab, "/v2/device/r3/monitoring")
        dash = _fixture("dashboards", "rcn-lab1-snmp.json")
        expected = []
        for p in dash["panels"]:           # independently of panels.py: the raw model
            exprs = " ".join(t.get("expr") or "" for t in p.get("targets") or [])
            if p["type"] != "row" and re.search(r"\$\{?device\b", exprs):
                expected.append(p["id"])
        assert len(expected) == 4
        drawn = [int(x) for x in re.findall(r'/panel/rcn-lab1-snmp/(\d+)', html)]
        assert sorted(drawn) == sorted(expected)
        assert panels.uses_variable('x{device=~"$device"}', "device")

    def test_the_rest_are_listed_with_why(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        text = _text(html)
        assert "panels left out: their queries do not select by device" in text
        for title in ("Devices online", "Devices offline", "LinkDown Logs"):
            assert title in text
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_the_selector_offers_only_dashboards_with_the_variable(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        offered = re.findall(r'role="option"[^>]*>\s*<span class="grow">([^<]+)', html)
        assert offered == ["RCN Lab 1 - SNMP per device"]
        assert "1 of the 5 Grafana holds" in _text(html)
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_dashboard_with_no_device_variable_draws_nothing_and_says_why(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring?dashboard=rcn-lab-overview")
        text = _text(html)
        assert "cannot be filtered to one device" in text and "None are drawn" in text
        assert "data-panel-src" not in html
        # None drawn, none asked for.
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked

    def test_no_dashboard_set_names_the_setting(self, lab):
        lab["settings"]["grafana_device_dashboard_uid"] = ""
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "No device dashboard is set for Lab" in html
        assert "Device dashboard UID" in html
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked

    def test_a_uid_grafana_does_not_hold_is_named_on_its_live_answer(self, lab):
        """Grafana's own 404, asked by the dashboards reader; the page asks nothing (C3166)."""
        lab["settings"]["grafana_device_dashboard_uid"] = "gone-uid"
        _reread_dashboards(lab)
        assert ("api/dashboards/uid/gone-uid", {}) in lab["fake"].gets          # it was ASKED
        del lab["fake"].gets[:]
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Grafana holds no dashboard with UID" in html and "gone-uid" in html
        assert "by Mercury's dashboards reader" in html
        assert _dashboard_gets(lab) == []

    def test_a_uid_the_stored_list_predates_is_drawn_never_called_gone(self, lab):
        """The operator's case (2026-09-30): nmas-device imported after the
        stored list was read. The dashboards reader asks Grafana for it by UID,
        and the page draws that answer, asking Grafana nothing itself (C3166)."""
        model = dict(_fixture("dashboards", "rcn-lab1-snmp.json"), title="NMAS device", uid="nmas-device")
        lab["fake"].extra["nmas-device"] = model
        lab["settings"]["grafana_device_dashboard_uid"] = "nmas-device"
        _reread_dashboards(lab)
        del lab["fake"].gets[:]
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Grafana holds no dashboard" not in html
        assert "data-panel-src" in html and "Read from Grafana by its UID" in html and "does not name nmas-device" in _text(html)
        code, body = _get_json(lab, "/v2/device/r3/panel/nmas-device/2")
        assert code == 200 and body.get("ok"), body
        assert _dashboard_gets(lab) == []

    def test_grafana_unreachable_is_not_confirmed_never_gone(self, lab):
        # The listing answered and the UID's own read did not: the reader holds "unknown".
        lab["fake"].unanswered = {"maybe-uid"}
        lab["settings"]["grafana_device_dashboard_uid"] = "maybe-uid"
        _reread_dashboards(lab)
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Grafana holds no dashboard" not in html
        assert "could not be asked about it" in html and "Whether it exists is not known" in html
        code, body = _get_json(lab, "/v2/device/r3/panel/maybe-uid/2")
        assert code == 503 and "could not be asked about it" in body["error"]
        # The page and the panel draw the reader's "unknown": neither asks Grafana again.
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked

    def test_a_found_answer_the_release_before_held_is_unchecked_never_unreachable(self, lab):
        """The release before kept a found UID's state and not its model: until the reader
        runs again it is unchecked, never "could not be asked" (expand, then contract)."""
        model = dict(_fixture("dashboards", "rcn-lab1-snmp.json"), title="NMAS device", uid="nmas-device")
        lab["fake"].extra["nmas-device"] = model
        lab["settings"]["grafana_device_dashboard_uid"] = "nmas-device"
        from modules.readers import grafana_dashboards

        value = grafana_dashboards.read(lab["fake"])
        found = [r for r in value["roles"] if r["uid"] == "nmas-device"]
        assert found and all(r["state"] == "found" and r.pop("dashboard") for r in found)
        _store("grafana-dashboards", value)
        del lab["fake"].gets[:]
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Grafana has not been asked about it" in html and "could not be asked" not in html
        assert _dashboard_gets(lab) == []                  # nor asked by the page

    def test_a_uid_no_answer_is_held_for_is_unchecked_never_gone(self, lab):
        """A UID the dashboards reader has not asked about (chosen on the page, or set since
        its last run) is drawn as unchecked; the page asks Grafana nothing (C3166)."""
        del lab["fake"].gets[:]
        _, html = _get(lab, "/v2/device/r3/monitoring?dashboard=never-asked")
        assert "Grafana holds no dashboard" not in html
        assert "Grafana has not been asked about it" in html
        code, body = _get_json(lab, "/v2/device/r3/panel/never-asked/2")
        assert code == 503 and "no answer from Grafana for it is held" in body["error"]
        assert _dashboard_gets(lab) == []

    def test_dashboards_not_read_yet_is_its_own_state(self, lab):
        _unstore("grafana-dashboards")
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "have not been read yet" in html and "data-panel-src" not in html
        # Not read yet is said, never fetched by the page itself (C3166).
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked

    def test_a_variable_listing_nothing_is_c232_named_never_a_blank(self, lab):
        lab["fake"].label_values = []
        hold_checks()   # the device-folds reader reads Grafana's new answer (C3166)
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        text = _text(html)
        assert "lists no devices at all" in text and "its address. Fix it in Grafana" in text
        assert "data-panel-src" in html            # the panels still try
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_device_the_variable_does_not_list_is_named(self, lab):
        lab["fake"].label_values = ["r1", "r2"]
        hold_checks()   # the device-folds reader reads Grafana's new answer (C3166)
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Prometheus holds no series for r3" in _text(html)
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_listed_device_draws_no_warning(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "notice-warn" not in html
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_no_note_sits_under_the_range_controls(self, lab):
        """2026-10-02: retention and step are on the controls' hover and behind the (i)."""
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring")
        assert "Prometheus serves up to" not in html and "Dashboards read" not in html
        assert re.search(r'<div class="seg" role="group" aria-label="Time range" '
                         r'title="The live store keeps 90 days\. Step \d+ s for ', html)
        assert 'data-manual="monitoring#time-range"' in html
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_range_past_the_limit_is_refused_naming_it_never_trimmed(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring?range=last+120d")
        # Said AT the control where it was typed (2026-10-02), naming the limit and the range.
        form = re.search(r'<form class="range-custom".*?</form>', html, re.S).group(0)
        assert 'aria-invalid="true" aria-describedby="range-in-err"' in form
        assert re.search(r'<p class="range-refused" id="range-in-err" role="alert">.*?'
                         r"Refused: the live store keeps 90 days, and no history store is set \(grafana_history_datasource_uid\); this range is 120 days\.", form, re.S)
        assert "data-panel-src" not in html and "notice-warn" not in html
        # Refused, never trimmed and never asked: no range reaches Prometheus.
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"

    def test_a_custom_range_is_carried_into_every_panel_url(self, lab):
        del lab["fake"].gets[:]
        asked = len(lab["fake"].queries)
        _, html = _get(lab, "/v2/device/r3/monitoring?range=last+3d")
        srcs = re.findall(r'data-panel-src="([^"]+)"', html)
        assert srcs and all("range=last+3d" in s or "range=last%203d" in s for s in srcs)
        # Carried into the panels' addresses, asked only when each panel asks.
        assert lab["fake"].gets == [] and len(lab["fake"].queries) == asked, \
            "the page asked Grafana or Prometheus"


class TestPanelData:
    def _panel(self, lab, pid, rng="1h"):
        r = lab["client"].get(f"/v2/device/r3/panel/rcn-lab1-snmp/{pid}?range={rng}")
        return r.status_code, r.get_json()

    def test_a_time_series_is_drawn_from_the_real_answer(self, lab):
        reads, queries = _asked(lab)
        code, p = self._panel(lab, 2)
        assert _asked(lab) == (reads, queries + 1), "not one query, and no dashboard read"
        assert code == 200 and p["ok"] and p["type"] == "timeseries" and p["unit"] == "bps"
        assert p["series"] and all(len(s["times"]) == len(s["values"]) for s in p["series"])
        # The dashboard's own legend ("in  {{ifName}}  {{ifAlias}}") filled from the labels.
        assert all(s["label"].startswith(("in ", "out ")) and "{{" not in s["label"] for s in p["series"])

    def test_the_query_is_the_dashboards_with_the_device_filled(self, lab):
        self._panel(lab, 2)
        sent = lab["fake"].queries[-1]["queries"]
        dash = _fixture("dashboards", "rcn-lab1-snmp.json")
        model = next(p for p in dash["panels"] if p["id"] == 2)
        exclude = next(v for v in dash["templating"]["list"] if v["name"] == "exclude")["current"]["value"]
        assert [q["expr"] for q in sent] == [t["expr"].replace("$device", "r3").replace("$exclude", exclude)
                                             for t in model["targets"]]
        assert all("$__rate_interval" in q["expr"] for q in sent)     # Grafana's own, left for Grafana
        assert lab["fake"].queries[-1]["from"] == "now-3600s"

    def test_the_table_is_rows_from_the_instant_answer(self, lab):
        """Drawn as Grafana draws it: the panel's own `organize` step drops
        the columns it excludes and renames the rest (Value is State), and the
        State column carries the panel's value mapping (1 up, 2 down)."""
        reads, queries = _asked(lab)
        code, p = self._panel(lab, 3)
        assert _asked(lab) == (reads, queries + 1), "not one query, and no dashboard read"
        assert code == 200 and p["type"] == "table" and p["rows"]
        assert p["columns"] == ["Description", "Interface", "State"]
        state = p["column_mappings"][2]
        assert state[0]["type"] == "value" and state[0]["options"]["1"]["text"] == "up"
        assert p["column_mappings"][:2] == [[], []]

    def test_a_panel_with_no_organize_step_keeps_its_columns(self):
        from modules import panels

        panel = {"type": "table", "targets": [{"refId": "A"}]}
        answer = {"results": {"A": {"frames": [{"schema": {"fields": [
            {"name": "Time"}, {"name": "Value", "labels": {"ifName": "Gi1", "device": "r3"}}]},
            "data": {"values": [[1], [1]]}}]}}}
        p = panels.render_payload(panel, answer, 3600)
        assert p["columns"][-1] == "value" and p["column_mappings"][-1] == []

    def test_an_empty_answer_is_an_empty_series_list_the_page_names(self, lab):
        lab["fake"].answers = {"rate(ifHCInOctets": _fixture("dsquery", "empty_device.json")["answer"]}
        reads, queries = _asked(lab)
        code, p = self._panel(lab, 2)
        assert _asked(lab) == (reads, queries + 1), "an empty answer was asked again"
        assert code == 200 and p["series"] == []

    def test_a_panel_that_does_not_select_the_device_is_refused(self, lab):
        asked = len(lab["fake"].queries)
        code, p = self._panel(lab, 101)
        assert code == 404 and "not a device panel" in p["error"]
        assert len(lab["fake"].queries) == asked, "Grafana was asked for a panel refused"

    def test_a_refused_range_and_a_grafana_failure_each_say_so(self, lab):
        asked = len(lab["fake"].queries)
        code, p = self._panel(lab, 2, "last+200d")
        assert code == 400 and "90 days" in p["error"]
        assert len(lab["fake"].queries) == asked, "Grafana was asked for a refused range"
        lab["fake"].fail_query = "HTTP 500 from Grafana"
        code, p = self._panel(lab, 2)
        assert code == 502 and "HTTP 500 from Grafana" in p["error"]

    def test_the_range_chosen_is_the_range_asked(self, lab):
        from modules import panels

        for rng, seconds in (("1h", 3600), ("last+3d", 259200), ("7d", 604800)):
            self._panel(lab, 2, rng)
            q = lab["fake"].queries[-1]
            assert q["from"] == f"now-{seconds}s", rng
            assert q["queries"][0]["intervalMs"] == panels.step_for(seconds) * 1000, rng   # the step widens

    def test_nothing_a_browser_sends_reaches_the_query(self, lab):
        lab["client"].get("/v2/device/r3/panel/rcn-lab1-snmp/2?range=1h&expr=up&device=r1")
        assert all("r1" not in q["expr"] and q["expr"] != "up" for q in lab["fake"].queries[-1]["queries"])


class TestRanges:
    def test_presets_and_relative_ranges_read_as_seconds(self):
        from modules import panels

        assert [panels.parse_range(t) for t in ("1h", "last 90 minutes", "3d", "last 2 hours", "")] \
            == [3600, 5400, 259200, 7200, 3600]

    @pytest.mark.parametrize("text", ["yesterday", "last 0d", "-3d", "3 weeks", "1h; drop"])
    def test_anything_else_is_refused_by_name(self, text):
        from modules import panels

        with pytest.raises(panels.RangeRefused, match="is not a range"):
            panels.parse_range(text)

    def test_the_limit_refuses_past_it_and_passes_at_it(self):
        from modules import panels

        panels.check_range(90 * 86400, "prometheus", panels.stores([], "Default"))
        with pytest.raises(panels.RangeRefused, match=r"the live store keeps 90 days, and no history store is set \(grafana_history_datasource_uid\); this range is 91 days"):
            panels.check_range(91 * 86400, "prometheus", panels.stores([], "Default"))
        with pytest.raises(panels.RangeRefused, match="30 days 1 hour"):
            panels.check_range(31 * 86400, "loki")

    def test_the_step_keeps_a_series_under_its_point_bound(self):
        from modules import panels

        for seconds in (900, 3600, 86400, 7 * 86400, 90 * 86400):
            step = panels.step_for(seconds)
            assert step >= 15 and seconds / step <= panels.MAX_POINTS, seconds


# ------------------------------------------------------------ the scripts

def _js(name):
    with open(os.path.join(ROOT, "static", "js", name), encoding="utf-8") as fh:
        return fh.read()


def _eval(name, api, expr):
    return dukpy.evaljs("var window = {};\n" + _js(name) + f"\nJSON.stringify(window.{api}.{expr});")


class TestTheShippedScripts:
    def test_a_value_is_formatted_in_its_unit(self):
        out = json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                               "formatValue ? [[1234567, 'bps'], [42.123, 'percent'], [null, 'bps'], [0, 'pps']]"
                               ".map(function (a) { return window.NMAS_PANELS.formatValue(a[0], a[1]); }) : 0"))
        assert out == ["1.23 Mb/s", "42.1%", "-", "0 p/s"]

    def test_series_are_aligned_with_gaps_left_null_never_zero(self):
        out = json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                               "alignSeries([{times: [1, 2, 3], values: [5, 6, 7]}, {times: [2, 4], values: [8, 9]}])"))
        assert out == [[1, 2, 3, 4], [5, 6, 7, None], [None, 8, None, 9]]

    def test_the_hover_readout_lists_each_series_value_largest_first(self):
        """C707 (the operator: "show detailed information like Grafana does when the mouse is
        hovering over the graph"): at a point, the time and every series with a value there,
        largest first, formatted in the panel's unit; a series with no value there is left
        out; no point, no readout."""
        data = "[[100, 200], [1, 3], [null, 5], [2, null]]"
        labels = "['device=r1', 'device=r2', 'device=r3']"
        out = json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                               f"hoverRows ? [window.NMAS_PANELS.hoverRows({data}, 1, {labels}, 'pps'),"
                               f" window.NMAS_PANELS.hoverRows({data}, 0, {labels}, 'pps'),"
                               f" window.NMAS_PANELS.hoverRows({data}, null, {labels}, 'pps')] : 0"))
        at1, at0, nowhere = out
        assert at1["time"] == 200
        assert [(r["label"], r["text"]) for r in at1["rows"]] == [("device=r2", "5 p/s"),
                                                                   ("device=r1", "3 p/s")]
        assert [r["label"] for r in at0["rows"]] == ["device=r3", "device=r1"]
        assert nowhere is None

    def test_a_stat_takes_the_kind_of_the_last_step_it_reaches(self):
        steps = json.dumps([{"color": "red", "value": None}, {"color": "orange", "value": 1},
                            {"color": "green", "value": 9}])
        out = json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                               f"thresholdKind ? [0, 3, 9].map(function (v) {{ return window.NMAS_PANELS.thresholdKind(v, {steps}); }}) : 0"))
        assert out == ["danger", "warn", "ok"]

    def test_an_age_reads_in_words(self):
        out = json.loads(_eval("nmas_v2.js", "NMAS_V2",
                               "ageWords ? [0, 30, 600, 7200, 259200].map(function (s) "
                               "{ return window.NMAS_V2.ageWords(1e6, 1e6 + s * 1000); }) : 0"))
        assert out == ["just now", "just now", "10 min ago", "2 h ago", "3 d ago"]

    def test_the_jump_box_goes_to_the_device_by_name_and_nowhere_when_empty(self):
        out = json.loads(_eval("nmas_v2.js", "NMAS_V2",
                               "jumpTarget ? [window.NMAS_V2.jumpTarget('/v2/device/', ' r3 '), "
                               "window.NMAS_V2.jumpTarget('/v2/device/', 'a/b'), "
                               "window.NMAS_V2.jumpTarget('/v2/device/', '  ')] : 0"))
        assert out == ["/v2/device/r3", "/v2/device/a%2Fb", ""]

    def test_the_keys_it_wires_are_in_the_vocabulary_and_each_is_heard(self, lab, monkeypatch,
                                                                       tmp_path):
        from modules import deploy_job, invalidation

        keys = json.loads(_eval("nmas_v2.js", "NMAS_V2", "KEYS"))
        assert keys and set(keys) <= set(invalidation.VOCABULARY)
        # A batch apply RUNNING (P.9 d2) listens for its job's announcements. `state()` always
        # names the network (C839: this stand-in lacked it, and the route raised KeyError).
        monkeypatch.setattr(deploy_job, "state", lambda job: {
            "job": job, "state": "running", "order": ["r3"], "elapsed_s": 1, "payload": None,
            "list": "Lab",
            "error": "", "steps": [{"device": "r3", "state": "running", "took_s": 1}]})
        # The device page's Capture card READING (7.3) listens for its preview job, the
        # Rotate card ROTATING for its job, and a card refused because its device is held for
        # the hold's release.
        from modules.nsot import capture_job, device_ops
        monkeypatch.setattr(capture_job, "get", lambda job: {"state": "running", "elapsed_s": 1})
        monkeypatch.setattr(device_ops, "busy_text", lambda l, h: "r3 is being deployed to")
        heard = " ".join(_get(lab, u)[1] for u in ("/v2/device/r3", "/v2/device/r3/overview",
                                                    "/v2/device/r3/monitoring", "/v2/attention",
                                                    "/v2/help/installation",
                                                    "/v2/monitoring/coverage/table",
                                                    "/v2/monitoring/apply/job/x",
                                                    "/v2/device/r3/capture/job/x",
                                                    "/v2/device/r3/rotate/job/x",
                                                    # Reload's card while its read runs (P.14).
                                                    "/v2/device/r3/reload/job/x",
                                                    "/v2/device/r3/ask?job=x",
                                                    # Tier 2's card while its command runs.
                                                    "/v2/device/r3/privileged?job=x&result="
                                                    "20261008T000000000000Z-" + "0" * 32,
                                                    "/v2/templates?list=Lab",
                                                    "/v2/credentials/profiles?list=Lab",
                                                    # Board R: a probe's card while it runs.
                                                    "/v2/credentials/profiles/read-account/"
                                                    "probe/job/x?network=Lab&device=r3",
                                                    # C2664: a profile's Test card while it
                                                    # runs (profile_test).
                                                    "/v2/credentials/profiles/test/job/x?"
                                                    "list=Lab&name=default",
                                                    "/v2/topology?list=Lab",
                                                    # A path trace shown (board D, C693).
                                                    "/v2/topology?list=Lab&trace=" + "e" * 32,
                                                    "/v2/logs?list=Lab",
                                                    "/v2/dhcp?list=Lab",
                                                    "/v2/onboard/discovered?list=Lab",
                                                    "/v2/history?tab=query&list=Lab",
                                                    # History's timeline (`history`, C2406).
                                                    "/v2/history?list=Lab",
                                                    # The device's NetBox tab (`netbox`, heard
                                                    # on History's timeline until C2406).
                                                    "/v2/device/r3/netbox",
                                                    # Heard there since Needs attention's list
                                                    # hears its store's key alone (C3166):
                                                    # History › Baselines (baselines), the
                                                    # device's Neighbours (adjacencies),
                                                    # Devices (pending), and Settings ›
                                                    # Installation › Connections' record
                                                    # stores (records).
                                                    "/v2/history?tab=baselines&list=Lab",
                                                    "/v2/device/r3/neighbours?list=Lab",
                                                    "/v2/devices?list=Lab",
                                                    "/v2/settings/installation?tab=connections",
                                                    # P7-05: the picker's list (lists,
                                                    # active_list), Settings' scope bar
                                                    # (lists), Access and identity at rest
                                                    # (posture), the emergency access backup card
                                                    # (breakglass).
                                                    "/v2/network/picker?next=/v2/",
                                                    "/v2/settings/scope?at=Lab",
                                                    "/v2/settings/installation?tab=access",
                                                    # The Time zone card, which the access tab
                                                    # loads (time_zone).
                                                    "/v2/settings/installation/time-zone",
                                                    "/v2/credentials?list=Lab",
                                                    # O8: the Console servers tab's region
                                                    # (console_servers).
                                                    "/v2/settings/installation?tab=console",
                                                    # S11: SDN's view region (sdn).
                                                    "/v2/sdn?list=Lab",
                                                    # P6: SDN › Apps' region
                                                    # (controller_deploy).
                                                    "/v2/sdn/apps?list=Lab",
                                                    # O6b: the console card while its run
                                                    # runs (console_ztp).
                                                    "/v2/onboard/console/7?list_name=Lab&run="
                                                    "20261022T000000000000Z-" + "0" * 32
                                                    + "&job=x",
                                                    # R5 (becced07): Troubleshooting ›
                                                    # Incidents' list (ai_step).
                                                    "/v2/incidents?list=Lab",
                                                    # The UX fork's 10a: Monitoring ›
                                                    # Overview (fleet_charts).
                                                    "/v2/monitoring/overview?list=Lab",
                                                    # C3166: Heartbeat windows (heartbeat_plan).
                                                    "/v2/monitoring/heartbeat"))
        from modules import device_page
        from modules.nsot import rotate_op
        from routes import device_v2
        monkeypatch.setattr(rotate_op, "plan", lambda l, h: {"ok": False, "device": h,
                                                             "list_name": l, "error": "x"})
        # This lab's list is in no registry, which a write path refuses: here only the card's
        # listener is asked for, so the device is found as the page finds it.
        monkeypatch.setattr(device_v2, "_named_device",
                            lambda n, l, t="": (*device_page.find_device(n), None))
        heard += lab["client"].post("/v2/device/r3/rotate/preview",
                                    data={"list": "Lab"}).get_data(as_text=True)
        # +6 2026-10-02: every key attention.SOURCE_KEYS names; +1 capture_preview (7.3);
        # +2 2026-10-03: rotation and device_holds (7.3's rotate card); +1 device_progress
        # (C370: a running job's stepper); +1 credential_health (P.21's reader, on Needs
        # attention); +1 coverage_reporting (Coverage's not-reporting reader).
        # +1 2026-10-06: templates (C516: the Templates table, heard on its page).
        # -1 2026-10-08: freshness (switched off, reader_job.RETIRED: nothing announces it).
        # +1 2026-10-08: reads (Show commands runs, Ask the device listens for its run's end).
        # +1 2026-10-08: privileged (Tier 2's card listens for its run's end).
        # +1 2026-10-10: records (the records-check reader; the Record stores section and
        # Needs attention's records source).
        # +1 2026-10-10: reload (Reload's card listens for its preview's and its run's end).
        # +1 2026-10-10: credentials (Credentials › Profiles re-reads a profile saved elsewhere).
        # +1 2026-10-10: topology (P.11's map redraws on the reader's announcement).
        # +1 2026-10-11: dhcp (the DHCP page redraws on the DHCP reader's announcement, C529).
        # -1 2026-10-11: lab_startup (the lab-startup reader left the product, C663).
        # +1 2026-10-11: saved_views (History › Query's saved views redraw when one is saved,
        # pinned or removed elsewhere, C667).
        # +1 2026-10-11: ztp_discovery (Onboard devices › Discovered redraws when a device
        # asks anew, is picked or goes quiet, board L).
        # +1 2026-10-12: path_trace (Topology redraws a shown path trace as each hop is read
        # and when it ends, board D, C693).
        # +1 2026-10-15: reveals (History's timeline and a device's History tab redraw when a
        # log line's reveal is recorded, C818).
        # +4 2026-10-15 (P7-05): lists and active_list (the top bar's network picker, and
        # Settings' scope bar for lists), posture (Access and identity at rest), breakglass
        # (Credentials' emergency access backup card).
        # +1 2026-10-16: host_keys (Needs attention and its count redraw when a device's SSH
        # host key is kept, refused or re-keyed, C906).
        # +1 2026-10-16: in_progress (the top bar's In progress chip reads again when a job
        # starts, finishes or its result is opened, C537).
        # +2 2026-10-22: console_ztp (out-of-band ZTP's card listens for its run's end, O6b)
        # and console_servers (Settings › Installation › Console servers redraws, O8).
        # +1 2026-10-25: ai_calls (History's fleet timeline redraws when an AI call is
        # recorded, the AI card's Test; Phase 8's 8.0b).
        # +1 2026-10-27: sdn (SDN › Controllers and Flows redraw on the sdn-controllers
        # reader's announcement, PHASE8_PLAN 17.1 S11).
        # +1 2026-11-03: scheduled_jobs (Needs attention redraws on the scheduled-jobs
        # reader's announcement, C2347).
        # +1 2026-11-03: ci_agreement (Needs attention redraws on the ci-agreement reader's
        # announcement, workstream 0).
        # +1 2026-11-05: diagnosis (Diagnose…'s card waits for its run's end and reads the
        # result by job id, H16).
        # +1 2026-11-08: controller_deploy (SDN › Apps and a controller app deploy's running
        # card redraw on the deploy's announcements, P6, C2677).
        # +2 2026-11-09: nsot_export (SDN › Apps' export card redraws when a network's NSOT
        # export is committed, C2777) and code_repo (the Code repository card and SDN › Apps
        # redraw on a save or a fetch, decision 8's registry).
        # +1 2026-11-11: people (a display name set or returned to its default, board E2a: the
        # name chip and Needs attention read again).
        # +1 2026-11-12: attention (Needs attention's background store recomputed and what its
        # list draws moved, C3166: the list reads the held value again); and -4 the same day:
        # scheduled_jobs, ci_agreement, approvals and credential_health, heard by Needs
        # attention alone, whose keys now reach its store and never the page.
        # +1 2026-11-12: time_zone (a person's time zone kept, by Change… or a first visit's
        # send: Settings' Time zone card reads again).
        # +2 2026-11-13: read_account (board R: Credentials' Read-only account on the devices
        # redraws when its coverage reader reads again) and read_account_probe (a probe's card
        # reads its job when the probe ends).
        # +1 2026-11-15: ai_step (R5, becced07: an AI investigation's live step, which the
        # Incidents list and an incident's stepper read again).
        # +1 2026-11-24: heal_decisions (C2851: History's timelines read again when a pass's
        # self-healing decisions are recorded).
        # +1 2026-11-28: assistant (the Assistant chat: a question being answered re-reads its
        # turn on each announced step, routes/assistant_v2.turn; heard below).
        # +1 2026-12-04: fleet_charts (the UX fork's step 10a: Monitoring › Overview redraws
        # when the fleet-charts reader stores a new answer; heard above).
        # +1 2026-12-05: activity_days (the UX fork's step 12b: Activity's bars redraw when the
        # activity-days reader stores a new count; heard above).
        # +1 -2 2026-12-08: history (C2406: History's timelines read again on it, sent beside
        # any write landing one of their records), and reveals and heal_decisions, heard by
        # those timelines alone, which now hear `history` in their place.
        # +1 2026-12-11: profile_test (C2664: a credential profile's Test card reads its job
        # when the test ends; heard above).
        # +1 2026-12-13: openflow_configure (C3082: SDN › Switches' Configure from NetBox… card
        # reads its job when the preview or the configure ends; heard below).
        # +1 2026-12-17: coverage (C3166: Monitoring › Coverage redraws when the coverage-fleet
        # reader stores a new grid; heard above, on its table).
        # +1 2026-12-17: heartbeat_plan (C3166: Heartbeat windows redraws its rows when the
        # heartbeat-plan reader stores a new plan; heard above).
        # +1 2026-12-17: device_overview (C3166: a device's Overview redraws when the
        # device-overview reader stores moved records or Intent row; heard above, on it).
        # +1 2026-12-21: history_newest (C3166: History's timeline card redraws when the
        # history-newest reader stores moved rows; heard on History's timeline).
        # +1 2026-12-23: history_index (C3166: History's filtered views redraw when the
        # timeline index re-reads a source whose rows moved; heard on History's timeline).
        # +1 2026-12-31: controller_preview (C2791: SDN › Apps' deploy preview card reads its
        # job when the preview ends; heard below).
        assert len(keys) == 70
        # Diagnose…'s card while its run runs (H16) is the one that listens for `diagnosis`;
        # it reads its job's network and kind, which the shared stand-in above does not carry.
        monkeypatch.setattr(capture_job, "get", lambda job: {
            "state": "running", "elapsed_s": 1, "list": "Lab", "kind": "diagnosis"})
        heard += " " + _get(lab, "/v2/device/r3/diagnose/job/x")[1]
        # SDN › Switches' Configure from NetBox… card while its preview runs listens for
        # `openflow_configure` (C3082).
        from modules import sdn_switches_page
        monkeypatch.setattr(capture_job, "get", lambda job: {
            "state": "running", "elapsed_s": 1, "list": "Lab",
            "kind": sdn_switches_page.PREVIEW_KIND})
        heard += " " + _get(lab, "/v2/sdn/switches/configure/job/x")[1]
        # SDN › Apps' deploy preview card while it reads listens for `controller_preview`
        # (C2791).
        from modules import sdn_apps_page
        monkeypatch.setattr(capture_job, "get", lambda job: {
            "state": "running", "elapsed_s": 1, "list": "Lab",
            "kind": sdn_apps_page.PREVIEW_KIND, "so_far": {"controller": "ctl"}})
        heard += " " + _get(lab, "/v2/sdn/apps/preview/job/x?list=Lab")[1]
        # The Assistant chat's working turn listens for `assistant` (the Assistant on, a turn
        # kept for the harness's person in this test's own folder).
        from modules import installation_settings
        from modules.ai import assistant_threads
        from tests.conftest import TEST_PERSON
        monkeypatch.setattr(installation_settings, "assistant_on", lambda: True)
        monkeypatch.setattr(assistant_threads, "_dir", lambda: str(tmp_path / "threads"))
        turn = assistant_threads.begin(TEST_PERSON, "Is r3 up?", "r3 (device) · Lab",
                                       "/v2/device/r3")["turn"]
        heard += " " + _get(lab, f"/v2/assistant/turn/{turn}")[1]
        unheard = [key for key in keys if f"nmas:{key} from:body" not in heard]
        assert unheard == [], unheard
        src = _js("nmas_v2.js")
        for key in keys:        # each written out, so the subscription scan reads it
            assert re.search(r"^\s*NMAS\.subscribe\('%s'" % key, src, re.M), key

    def test_the_dashboards_reader_announces_a_change_and_not_a_read_time(self):
        from modules.readers import grafana_dashboards as G

        a = {"dashboards": {"x": {"title": "X"}}, "datasources": [], "read_at": 1}
        assert not G.changed(a, dict(a, read_at=2))
        assert G.changed(a, dict(a, dashboards={"x": {"title": "Y"}}))
        assert G.READER.announce_at_least_every == G.KEEPALIVE_SECONDS > 0

    def test_a_data_value_reaches_the_screen_as_text_never_markup(self):
        src = _js("nmas_panels.js")
        # Comments stripped: the file's own header explains the rule and names it.
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", src, flags=re.S)
        assert "innerHTML" in src and "innerHTML" not in code and "insertAdjacentHTML" not in code
        assert "textContent" in src


# ------------------------------------------------ the spike review's fixes

TEAM = "example-team.cloudflareaccess.com"
AUD = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
TUNNEL = "192.0.2.21"


@pytest.fixture(scope="module")
def signing_key():
    from cryptography.hazmat.primitives.asymmetric import rsa
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def access(monkeypatch, signing_key):
    """Cloudflare Access configured, verifying against a key this test holds:
    the REAL `identify()` runs (the module's tests opt out of the harness's
    stand-in person with `real_identity`)."""
    from modules import identity

    values = {"cf_access_team_domain": TEAM, "cf_access_aud": AUD,
              "cf_access_trusted_peers": TUNNEL}
    monkeypatch.setattr(identity, "_setting", lambda key, default=None: values.get(key, default))

    class _Key:
        key = signing_key.public_key()

    verified = []

    class _Client:
        def get_signing_key_from_jwt(self, token):
            verified.append(token)
            return _Key()

    monkeypatch.setattr(identity, "_get_jwks_client", lambda: _Client())
    # The assertions sent to verification, in order: read by the tests, never by identity
    # (which asks `_setting` for its three keys alone).
    values["verified"] = verified
    return values


def _assertion(key, email="operator@example.com"):
    import jwt
    now = int(time.time())
    return jwt.encode({"type": "app", "aud": AUD, "iss": f"https://{TEAM}", "email": email,
                       "iat": now, "exp": now + 600, "sub": "uuid-1"}, key, algorithm="RS256")


@pytest.mark.real_identity
class TestTheViewerIsTheVerifiedIdentity:
    """The spike drew every person as `unauthenticated` (the operator,
    2026-09-30): it read `request_actor()`, which answers only inside a GATED
    request, and a GET page is never gated. Now the page and every fragment
    draw `identity.viewer()`, the same `identify()` the gate and
    `/identity/status` (today's pages) call."""

    def _ask(self, lab, url, token=None, peer=TUNNEL):
        headers = {"Cf-Access-Jwt-Assertion": token} if token else {}
        r = lab["client"].get(url, headers=headers, environ_base={"REMOTE_ADDR": peer})
        return r.get_data(as_text=True)

    def test_the_page_and_a_fragment_draw_the_verified_person(self, lab, access, signing_key):
        token = _assertion(signing_key)
        for url in ("/v2/device/r3", "/v2/who"):
            del access["verified"][:]
            html = self._ask(lab, url, token)
            # The person drawn is the assertion verified: the token sent reached the key.
            assert access["verified"] and set(access["verified"]) == {token}, url
            assert 'data-identified="yes"' in html, url
            # Board E2a: the verified person, by display name (the part before the "@").
            assert ">operator<" in html and "unauthenticated" not in html, url
            assert "operator@example.com" not in html, url

    def test_it_agrees_with_the_path_todays_pages_use(self, lab, access, signing_key):
        token = _assertion(signing_key, email="second@example.com")
        status = lab["client"].get("/identity/status", headers={"Cf-Access-Jwt-Assertion": token},
                                   environ_base={"REMOTE_ADDR": TUNNEL}).get_json()
        assert status["is_identified"] and status["actor"] == "second@example.com"
        assert set(access["verified"]) == {token}, "the status read another assertion"
        # Board E2a: the chip draws that same person by display name.
        del access["verified"][:]
        assert ">second<" in self._ask(lab, "/v2/who", token)
        assert set(access["verified"]) == {token}, "the chip drew an assertion it did not verify"

    def test_no_assertion_is_refused_and_says_why(self, lab, access):
        for url in ("/v2/device/r3", "/v2/who"):
            html = html_mod.unescape(self._ask(lab, url))
            assert access["verified"] == [], f"{url}: a signing key was asked with nothing to verify"
            assert 'data-identified="no"' in html and "Not identified" in html, url
            assert "carried no Cf-Access-Jwt-Assertion header" in html, url

    def test_a_valid_assertion_from_an_untrusted_peer_is_refused(self, lab, access, signing_key):
        token = _assertion(signing_key)
        html = self._ask(lab, "/v2/who", token, peer="192.0.2.99")
        # The signature is good (the key verified it): the refusal is the peer's alone.
        assert set(access["verified"]) == {token}
        assert 'data-identified="no"' in html and "operator@example.com" not in html

    def test_the_recorded_actor_agrees_with_the_viewer_on_an_ungated_request(
            self, lab, access, signing_key):
        """`request_actor()` answered `unauthenticated` here, on the same verified request,
        which is exactly what the chip showed (C233) and what every ungated route recorded
        (B2, W2 2026-10-16). It now reads the same verification the viewer draws."""
        import app as A
        from modules import identity

        with A.app.test_request_context("/v2/who", headers={
                "Cf-Access-Jwt-Assertion": _assertion(signing_key)},
                environ_base={"REMOTE_ADDR": TUNNEL}):
            assert identity.request_actor() == "operator@example.com"
            assert identity.viewer().actor == "operator@example.com"

    def test_no_v2_route_reads_the_gate_only_actor(self):
        src = open(os.path.join(ROOT, "routes", "device_v2.py"), encoding="utf-8").read()
        code = re.sub(r'""".*?"""', "", src, flags=re.S)
        assert "request_actor(" not in code and "identity.viewer()" in code


class TestTheModelAndPlatform:
    def _golden(self, name):
        return open(os.path.join(ROOT, "tests", "fixtures", "configs", "fleet", f"{name}.cfg"),
                    encoding="utf-8").read()

    def test_the_model_is_read_from_the_committed_golden_with_its_basis(self):
        from modules import device_page as D

        assert D.model_from_golden(self._golden("r2")) == ("C8000V", "the saved config's Chassis type line")
        model, basis = D.model_from_golden(self._golden("s1"))
        assert model == "vios_l2" and "image line" in basis and "no chassis model" in basis
        assert D.model_from_golden("hostname x\nlicense udi pid ISR4331/K9 sn X\n") == \
            ("ISR4331/K9", "the saved config's license udi line")
        assert D.model_from_golden("hostname x\n")[0] == ""
        assert D.model_from_golden("")[1] == "no committed saved config to read it from"

    def test_the_page_names_model_and_platform_and_where_each_came_from(self, lab, monkeypatch):
        import modules.device as device_mod

        rows = [dict(r, platform="cisco_iosxe") for r in device_mod.load_saved_devices("x")]
        monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: rows)
        before = _asked(lab)
        text = html_mod.unescape(_get(lab, "/v2/device/r3")[1])
        assert _asked(lab) == before, "the page asked Grafana as it drew"
        assert "C8000V" in text and "cisco_iosxe" in text
        assert "from the saved config's Chassis type line" in text and "from the inventory" in text

    def test_the_title_names_its_kind_in_words_beside_the_name(self, lab, monkeypatch):
        """Stage 5 step 5 (C's head, "r2 IOS-XE router · C8000V"): the platform in words and
        the model sit beside the device's name in its title, the platform's key and each
        one's source on hover; the line under the title no longer repeats them."""
        import re

        import modules.device as device_mod
        from modules.nsot.platform import FACT_WORDS

        rows = [dict(r, platform="cisco_iosxe") for r in device_mod.load_saved_devices("x")]
        monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: rows)
        html = _get(lab, "/v2/device/r3")[1]
        h1 = re.search(r"<h1>(.*?)</h1>", html, re.S).group(1)
        kind = re.search(r'<span class="doc-kind" data-kind>(.*)</span>', h1, re.S).group(1)
        assert re.sub(r"<[^>]+>", "", kind).strip() == f"{FACT_WORDS['cisco_iosxe']} · C8000V"
        assert 'title="cisco_iosxe, from the inventory"' in kind
        sub = re.search(r'<p class="sub">(.*?)</p>', html, re.S).group(1)
        assert "C8000V" not in sub and "cisco_iosxe" not in sub, sub
        # What the title stands on: the inventory row the page read names that platform.
        assert next(r for r in rows if r["hostname"] == "r3")["platform"] == "cisco_iosxe"

    def test_a_device_with_no_golden_says_so(self, lab):
        from modules.nsot import repo as R
        head = R.git(lab["repo"], "rev-parse", "HEAD")[1]
        text = html_mod.unescape(_get(lab, "/v2/device/r9/overview")[1])
        # Saying so commits nothing for r9.
        assert R.git(lab["repo"], "rev-parse", "HEAD")[1] == head
        assert "no committed saved config to read it from" in text


class TestThePanelsFollowTheDashboardsLayout:
    def test_the_layout_is_the_dashboards_own_order_width_and_rows(self):
        from modules import panels

        dash = _fixture("dashboards", "rcn-lab1-snmp.json")
        from modules.readers import grafana_dashboards as G
        drawn, _ = panels.split_device_panels({"panels": G._panels(dash)}, "device")
        items = panels.layout(drawn)
        rows = [i["title"] for i in items if i["kind"] == "row"]
        placed = [(i["panel"]["id"], i["x"], i["w"], i["h"]) for i in items if i["kind"] == "panel"]
        assert rows == ["Fleet reachability", "$device"]
        # 102 keeps its place beside 101, which is left out; the device panels
        # are full width in Grafana too.
        assert placed == [(102, 12, 12, 6), (2, 0, 24, 9), (3, 0, 24, 9), (4, 0, 24, 7)]

    def test_rearranging_in_grafana_rearranges_the_page(self, lab):
        """A minimal edit of the real model: throughput and errors side by side
        at the top of the row, the rest where they were."""
        from modules import reader_job

        path = reader_job.store_path("grafana-dashboards")
        doc = json.load(open(path, encoding="utf-8"))
        for p in doc["last_good"]["value"]["dashboards"]["rcn-lab1-snmp"]["panels"]:
            if p["id"] == 2:
                p["gridPos"] = {"x": 0, "y": 8, "w": 12, "h": 9}
            if p["id"] == 4:
                p["gridPos"] = {"x": 12, "y": 8, "w": 12, "h": 9}
            if p["id"] == 3:
                p["gridPos"] = {"x": 0, "y": 17, "w": 24, "h": 15}
        json.dump(doc, open(path, "w", encoding="utf-8"))
        del lab["fake"].gets[:]
        html = _get(lab, "/v2/device/r3/monitoring")[1]
        # The layout drawn is the stored one: no dashboard is read from Grafana for it.
        assert _dashboard_gets(lab) == []
        order = [(int(i), x, w) for x, w, i in re.findall(
            r'class="panel gx-(\d+) gw-(\d+)"[^>]*panel/rcn-lab1-snmp/(\d+)', html)]
        assert order == [(102, "12", "12"), (2, "0", "12"), (4, "12", "12"), (3, "0", "24")]
        assert '<h2 class="panel-row">r3</h2>' in html

    def test_a_panel_overhanging_the_grid_is_clamped_never_wrapped(self):
        from modules import panels

        items = panels.layout([{"id": 1, "gridPos": {"x": 20, "y": 0, "w": 12, "h": 2}}])
        assert (items[0]["x"], items[0]["w"], items[0]["h"]) == (20, 4, 3)

    def test_the_chart_height_follows_gridpos_h(self):
        out = json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                               "chartHeight ? [15, 7, 2, null].map(function (h) "
                               "{ return window.NMAS_PANELS.chartHeight(h); }) : 0"))
        assert out == [380, 140, 120, 170]

    def test_every_column_start_and_width_has_its_rule(self):
        css = open(os.path.join(ROOT, "static", "css", "nmas-v2.css"), encoding="utf-8").read()
        for i in range(24):
            assert f".gx-{i} {{ grid-column-start: {i + 1}; }}" in css
        for i in range(1, 25):
            assert f".gw-{i} {{ grid-column-end: span {i}; }}" in css
        assert ".panels > .panel, .panels > .panel-row { grid-column: 1 / -1; }" in css


class TestTheSelectorSaysWhyItOffersOne:
    def test_the_count_is_said_beside_it_and_the_rest_are_listed_with_why(self, lab):
        del lab["fake"].gets[:]
        text = html_mod.unescape(_text(_get(lab, "/v2/device/r3/monitoring")[1]))
        assert _dashboard_gets(lab) == [], "the count was read from Grafana, not the store"
        assert "1 of 5 dashboards can show a single device" in text
        assert "Not offered: 4 dashboards that cannot show a single device" in text
        assert text.count("no variable named device") == 4
        assert "Node Exporter Full" in text


class TestValueMappings:
    """The operator (2026-09-30): "Yes" and "up" instead of 1, in the app,
    for every dashboard. Grafana's value, range and special kinds, from the
    REAL mappings in rcn-lab1-snmp (panel 104's defaults; panel 3's override
    on its renamed State field)."""

    REAL = [{"options": {"1": {"color": "green", "index": 0, "text": "Up"},
                         "2": {"color": "red", "index": 1, "text": "Down"},
                         "7": {"color": "yellow", "index": 2, "text": "Lower Layer Down"}},
             "type": "value"}]

    def _map(self, values, mappings):
        return json.loads(_eval("nmas_panels.js", "NMAS_PANELS",
                                f"mapValue ? {json.dumps(values)}.map(function (v) {{ "
                                f"return window.NMAS_PANELS.mapValue(v, {json.dumps(mappings)}); }}) : 0"))

    def test_the_real_value_mapping(self):
        assert self._map([1, 2, 7, "1", 1.0, 5], self.REAL) == [
            {"text": "Up", "kind": "ok"}, {"text": "Down", "kind": "danger"},
            {"text": "Lower Layer Down", "kind": "warn"}, {"text": "Up", "kind": "ok"},
            {"text": "Up", "kind": "ok"}, None]

    def test_range_and_special_and_none(self):
        m = [{"type": "range", "options": {"from": 0, "to": 0.5, "result": {"text": "No", "color": "red"}}},
             {"type": "range", "options": {"from": 0.5, "to": None, "result": {"text": "Yes", "color": "green"}}},
             {"type": "special", "options": {"match": "null", "result": {"text": "no data", "color": "text"}}}]
        assert self._map([0, 1, None], m) == [{"text": "No", "kind": "danger"}, {"text": "Yes", "kind": "ok"},
                                              {"text": "no data", "kind": ""}]
        assert self._map([1], []) == [None]

    def test_the_reader_keeps_the_real_mappings_and_the_organize_step(self):
        from modules.readers import grafana_dashboards as G

        dash = _fixture("dashboards", "rcn-lab1-snmp.json")
        got = {p["id"]: p for p in G._panels(dash) if p.get("type") != "row"}
        assert got[104]["mappings"] == self.REAL
        assert got[3]["field_mappings"]["State"][0]["options"]["2"]["text"] == "down"
        assert got[3]["organize"]["rename"] == {"Value": "State", "ifAlias": "Description", "ifName": "Interface"}
        assert "device" in got[3]["organize"]["exclude"]

    def test_the_drawing_uses_them(self):
        src = _js("nmas_panels.js")
        assert "mapValue(p.value, p.mappings)" in src                         # a stat
        assert "mapValue(p.rows[i][j], (p.column_mappings || [])[j])" in src  # a table cell
        assert "mapValue(v, p.mappings)" in src                               # a stepped axis


@pytest.mark.parametrize("network", ["Default", "Elsewhere"])
def test_c972_the_alerts_check_reads_its_own_networks_store(monkeypatch, network):
    """C972: the device page's Alerts check reads the grafana-alerts store of the device's own
    network (the reader keeps one per network's Grafana, `per_group`), never Default's for
    every network: an alert held only in another network's store is not this device's."""
    from modules import device_page, reader_job

    stores = {"Default": {"instances": [{"kind": "condition", "device": "edge1",
                                         "address": "", "rule": "Default's rule"}]},
              "Elsewhere": {"instances": [{"kind": "condition", "device": "edge1",
                                           "address": "", "rule": "Elsewhere's rule"}]}}
    asked = []

    def doc(value):
        return {"state": "ok", "doc": {"last_good": {"value": value,
                                                     "value_at": "2026-12-25T00:00:00Z"}}}

    monkeypatch.setattr(reader_job, "read_cached_for", lambda name, lst: (
        asked.append((name, lst)), doc(stores[lst]))[1])
    monkeypatch.setattr(reader_job, "read_cached", lambda name: doc(stores["Default"]))
    check = device_page.alerts_check("edge1", "192.0.2.41", network)
    assert asked == [("grafana-alerts", network)], asked
    assert f"{network}'s rule" in check["text"], check
    other = "Default" if network == "Elsewhere" else "Elsewhere"
    assert f"{other}'s rule" not in check["text"], check


def test_c901_the_intent_editor_numbers_one_line_a_number():
    """C901: the intent editor's gutter (`gutterNumbers`), one number a line, as the text box
    never wraps one: an empty document is line 1, a trailing line end opens the next."""
    out = json.loads(_eval("nmas_v2.js", "NMAS_V2",
                           "gutterNumbers ? [window.NMAS_V2.gutterNumbers(''), "
                           "window.NMAS_V2.gutterNumbers('a: 1\\nb: 2'), "
                           "window.NMAS_V2.gutterNumbers('a: 1\\n')] : 0"))
    assert out == ["1", "1\n2", "1\n2"]
