"""No page load or badge poll waits on Grafana, Loki, Prometheus, NetBox, Kea or a device
(C3166; the operator's rule, 2026-11-12, CLAUDE.md: "every page draws at once from data the
background already holds").

Every GET page route the interface reaches is requested through the real app: the pages a
person navigates to (followed by their links from Needs attention and the device pages, on
tests/test_device_v2.py's lab with tests/interface_pages.py's seed), and every GET those pages
ask for (each `hx-get` and `href` they carry, with its query, and each chart's
`data-panel-src`, which its panel island fetches once the page has drawn). Grafana, Loki,
Prometheus, NetBox and Kea are configured (each integration's address set, `IntegrationClient.url`,
`netbox_client.get_netbox_config`), and every HTTP request this process makes is a COUNTER
(`requests.Session.request`, which every integration client, NetBox's included, sends
through), as is the SSH opener (modules/connection.py's `open_ssh`, `read_host_key`,
`open_pinned_transport`), and Needs attention's computation (`attention.run_source`). Each
counted call raises at once, as an unreachable service does, so a page draws its failure and
the walk goes on. Counted per route: a route that calls out is on `NOT_YET_CONVERTED` (the
shrinking list of the routes the operator's plan converts in its slices 2 and 3) or on
`PRESSES` (a person's press, whose preview stays live and binds its hash), each with why, or
the test fails. `NOT_YET_CONVERTED` only shrinks (`FROZEN`, and tests/ratchet_lists.py).

What it cannot see, stated: a call a route makes only with data this lab does not hold (a
NetBox network's device, a Kea subnet), or only on a cache's miss after another route filled
it; a route no page reaches by a literal address. Those routes are on the lists by the
survey's reading of their code (~/Documents/nmas-reports/perf-survey-2026-11-12.md), not by
this measurement.
"""

import contextlib
import pathlib
import re
import tempfile
import time
from html import unescape
from urllib.parse import parse_qsl, urlsplit

import pytest

#: The routes that still wait on a source on a request (the survey of 2026-11-12, C3166), by
#: endpoint, each with what it waits on and the slice that converts it. Only shrinks: a slice
#: removes its own routes; slice 1 removed Needs attention's three (`v2.landing`,
#: `v2.attention_list`, `device_v2.attention_count`); slice 2 removed the Logs tab, the drift
#: row's part and Syslog by device's two (`LOGS_CONVERTED`); slice 3's first piece removed the
#: header's badge, Devices' two and Neighbours (`HELD_CONVERTED`).
NOT_YET_CONVERTED = {
    # Slice 3: the rest. The device page's header reads the drained reader (slice 3's first
    # piece), and the page opened at a tab that reads outside draws that tab's slot; the
    # tabs' own routes below still wait until each is converted.
    # A device's rows are not the network's held rows filtered: 6 of the 49 sources differ
    # (measured on the host 2026-12-23: the rows' device lists, the AI calls' depth, the saved
    # configs' marks), so the index holds the network's view only (`INDEX_CONVERTED`).
    "device_v2.history": "git log and about 50 stores: a device's rows, not yet held",
    "device_v2.history_more": "git log and about 50 stores: a device's rows, not yet held",
}

#: `NOT_YET_CONVERTED` as slice 1 left it: the list may lose a route, never gain one (the
#: operator's condition, 2026-11-12; tests/ratchet_lists.py holds the same across commits).
FROZEN = frozenset({
    "device_v2.logs", "device_v2.drift", "v2.history_query_syslog", "logs_v2.region",
    "v2.history_ask_logs", "v2.history_ask_logs_region", "device_v2.device",
    "device_v2.drained", "device_v2.overview", "device_v2.netbox", "device_v2.neighbours",
    "device_v2.monitoring", "device_v2.panel", "device_v2.history", "device_v2.history_more",
    "device_v2.rekey", "device_v2.diagnose_card", "device_v2.diagnose_unreachable",
    "device_v2.pending_progress", "v2.devices", "v2.devices_table", "v2.monitoring_panel",
    "v2.heartbeat", "v2.history_page", "v2.history_timeline", "v2.history_timeline_more",
    "v2.history_remote", "v2.history_query_metric", "v2.history_query_metric_data",
    "v2.history_ask_metrics", "v2.history_ask_metrics_region", "console_ztp_v2.offer_view",
    "oob_onboard_v2.source_view", "v2.coverage", "v2.coverage_table", "device_v2.monitored_by",
    "v2.profile_apply", "v2.profile_apply_preview", "v2.devices_deploy", "device_v2.deploy",
    "v2.history_reapply", "templates_v2.check"})

#: A person's press, never a page load: a preview a person asks for, busy on its control,
#: binding its hash to what the confirm sends (CLAUDE.md: what is confirmed is what is sent),
#: so it reads its source live, on purpose.
PRESSES = {
    "dhcp_v2.reservation_preview": "Add reservation…'s preview: Kea read live, its hash bound",
    "dhcp_v2.subnet_preview": "Add subnet…'s preview: Kea read live, its hash bound",
    "dhcp_v2.exclusion_preview": "Exclude a range…'s preview: Kea read live, its hash bound",
    "dhcp_v2.lease_preview": "Release a lease…'s preview: Kea read live, its hash bound",
    "device_v2.retire": ("Retire…'s preview: NetBox and Kea read live, its hash bound; asked "
                         "by the Actions menu, the reason typed, and the device page's "
                         "starting slot once the page has drawn (C3166), never by the page"),
    "device_v2.prerequisite_offer": ("Configure it…'s plan (C4470): `show file systems` read "
                                     "live for the archive's value, its hash bound"),
    "v2.monitoring_recommended": ("Add to the N missing it…'s plan (C4471): `show file "
                                  "systems` read live on each device, its hash bound"),
    "device_v2.deploy": ("Deploy…'s preview: the plan (`plan_devices`, 0.5 to 1.7 s a device "
                         "on the host) planned live, its program's hash bound; asked by the "
                         "Actions menu, the form's changes, and the device page's starting "
                         "slot once the page has drawn (C3166), never by the page"),
    "v2.profile_apply_preview": ("the batch preview (Devices › Plan a deploy, Monitoring's "
                                 "Apply): every device planned live, the confirm bound to "
                                 "their hashes; asked by the form's changes and the page's "
                                 "starting slot once the page has drawn (C3166), never by "
                                 "the page"),
    "v2.history_reapply_preview": ("Re-apply's preview: every device the fleet snapshot "
                                   "holds planned live, the confirm bound to their "
                                   "hashes; asked by the page's starting region once the "
                                   "page has drawn (C3166), never by the page"),
    "templates_v2.check": ("Approve…'s check: every bound device rendered back through the "
                           "template live (about 1 s a template on the host), the confirm "
                           "bound to its fingerprint; asked by the row's Approve…, and the "
                           "page's starting slot once the page has drawn (C3166), never by "
                           "the page"),
    "device_v2.rekey": ("Re-key's preview (C906): the key the device answers with read live, "
                        "the confirm bound to both keys; asked by the Actions menu, Preview it "
                        "again, and the device page's starting slot once the page has drawn "
                        "(C3166), never by the page"),
    # C3204: the logs builder's page asks Loki nothing (slice 2 moved its bounds and labels to
    # the loki-labels reader; an address carrying ask=1 draws a slot that asks this region);
    # the region asks Loki only for Ask's answer, a person's question: Ask, Older, Ask again,
    # or the slot of a link that carries it, drawn in place, Ask busy on itself.
    "v2.history_ask_logs_region": ("Ask's answer (ask=1), the person's question to Loki, "
                                   "asked live in place while Ask is busy; its page waits on "
                                   "nothing (C3204)"),
    # C3166: the metrics builder's page asks Prometheus nothing; it draws the builder's
    # starting slot, which asks this region with the page's address once the page has drawn.
    "v2.history_ask_metrics_region": ("the metrics builder, each choice and Ask a person's "
                                      "press: Prometheus's metrics for the range, the chosen "
                                      "metric's labels and the answer, read live in place "
                                      "while the control is busy, and asked by its page's "
                                      "starting slot once the page has drawn; its page waits "
                                      "on nothing"),
}

#: Needs attention's three routes, converted by slice 1: they read the background store. The
#: UX fork's step 5a (C4452) adds Settings › System health's two, which draw the same value,
#: and step 5b Home's tiles, which draw held readers' values and local records.
CONVERTED = ("v2.landing", "v2.attention_list", "device_v2.attention_count",
             "v2.system_health", "v2.system_health_list", "v2.home_tiles")
#: Slice 2's four (C3166): they draw the logs-tail reader's buffer. The walk reaches the Logs tab
#: by its links, and the other three as `UNLINKED` asks them.
LOGS_CONVERTED = ("device_v2.logs", "device_v2.drift", "v2.history_query_syslog",
                  "logs_v2.region")
#: Slice 3's timeline index (C3166, modules/history_index.py): History's page, its card and
#: Load more draw a network's view from its held reads. This walk runs no background worker,
#: so it cannot see them: tests/test_history_index.py counts that, the network held, each reads
#: no source on a request, and that a device's view (the device filter, and the tab's two
#: routes, still `NOT_YET_CONVERTED`) still does.
INDEX_CONVERTED = ("v2.history_page", "v2.history_timeline", "v2.history_timeline_more")
#: The parts the walk's lab draws no link to (C3202): the drift row's part (the lab keeps no
#: drift run, so the Overview draws no Drift row), and Syslog by device with a device opened,
#: its region and the part asking Loki for the lines before the logs-tail reader's buffer (its
#: ``before`` a time in the default 7-day range, set when the walk runs). Asked directly, so a
#: call out from any of them is counted as every linked route's is.
UNLINKED = ("/v2/device/r3/drift", "/v2/history/query/syslog?d=r3", "/v2/logs/view?d=r3",
            "/v2/logs/older?d=r3&before={before}",
            # A metrics question with a device chosen (C3166): its page draws the interface
            # part's slot, which the walk then follows.
            "/v2/history/query/metric/errors?list=Lab&d=r3",
            # Diagnose… for a device Mercury cannot reach (C3166): an alert's card and a
            # can't-fix row link it; no page of this walk draws one.
            "/v2/device/r3/diagnose/unreachable?list=Lab",
            # Heartbeat windows (C3166): the heartbeat check's Needs attention row links it;
            # this walk raises no such row.
            "/v2/monitoring/heartbeat",
            # A Monitoring overview panel's series (C3166, a part its panel island fetches):
            # this walk's network sets no fleet dashboard, so no page draws one; the overview
            # dashboard the lab's Grafana holds, its "Devices online" panel.
            "/v2/monitoring/panel/rcn-lab-overview/3?list=Lab&range=1h")
#: A part a page asks for once it has drawn (``hx-trigger="load"``), whose question goes to a
#: source on purpose while the page itself waits on nothing: the design's "Loading older lines"
#: (C3166). Like `PRESSES`, a kind of route by design, each with its why; never a route still
#: to convert, which is `NOT_YET_CONVERTED`'s.
LATER_PARTS = {
    "logs_v2.older": ("Syslog by device's lines older than the logs-tail reader's buffer: one "
                      "Loki query of at most 50 lines, asked once the region has drawn"),
    "device_v2.collector": ("a device's Monitoring tab's collector side, asked when a person "
                            "opens it (toggle once): one instant Prometheus query a "
                            "subscription, the AI's stream_series read (C3720), so whether "
                            "its stream has data is now's; the tab waits on nothing"),
    # C3166: a metrics question's page (`v2.history_query_metric`) asks no source; its two
    # parts do, each asked once the page has drawn.
    "v2.history_query_metric_names": ("a metrics question's interface choices for the device "
                                      "chosen: one instant Grafana query for the names its "
                                      "series carries, asked once the page has drawn"),
    "v2.history_query_metric_logql": ("Ask your own's LogQL answer, the person's query from "
                                      "the address: one bounded Loki query_range, asked once "
                                      "the page has drawn"),
    # C3166: the three routes a chart's panel island fetches once its page or tab has drawn
    # (`data-panel-src`, static/js/nmas_panels.js), each chart drawn when its answer arrives.
    "v2.history_query_metric_data": ("a metrics question's chart: its series, asked by the "
                                     "chart's panel island once the page has drawn (one "
                                     "Grafana query_range, Loki's for a LogQL), the chart "
                                     "drawn when it answers"),
    "device_v2.panel": ("a device's Performance panel: its series for the range chosen, asked "
                        "by the panel island once the tab has drawn (the dashboard's own "
                        "query through Grafana), the chart drawn when it answers"),
    "v2.monitoring_panel": ("a Monitoring overview panel: its series for the range chosen, "
                            "asked by the panel island once the page has drawn (the "
                            "dashboard's own query through Grafana), the chart drawn when it "
                            "answers"),
}
#: Slice 3's first piece (C3166): the header's Drained badge and Devices draw the drained
#: reader's value, the Neighbours tab the adjacencies reader's (tests/test_held_readers.py).
#: History's remote header draws the remote-publication reader's (its uncommitted paths too;
#: tests/test_remote_setup_v2.py holds that it runs no git, which no counter here sees).
#: A pending device's progress part (`device_v2.pending_progress`) left the list drawing the
#: onboarding-progress reader's stage; the walk requests no such part, so
#: tests/test_onboarding_progress.py holds that it asks Kea nothing.
#: Coverage's page and table (`v2.coverage`, `v2.coverage_table`) left the list drawing the
#: coverage-fleet reader's grid; local work no counter here sees, so
#: tests/test_coverage_fleet_reader.py counts that a load and a redraw compute no grid.
#: Profile's page, region and rows (`v2.monitoring_profile`, `..._table`, `..._rows`) count
#: from that same held grid (C4554); tests/test_monitoring_profile_v2.py counts that no load
#: computes one. A device's Monitored by card (`device_v2.monitored_by`) draws its own row of
#: it (C3166); tests/test_profile_apply_v2.py (`TestMonitoredBy`) counts the same. The device's
#: NetBox tab (`device_v2.netbox`) draws the netbox-lag reader's stored record of the device,
#: its three NetBox reads gone (C3166). History's metrics question (`v2.history_query_metric`)
#: asks no source: a LogQL answer and a device's interface names are its two `LATER_PARTS`.
#: Diagnose's card (`device_v2.diagnose_card`) and Diagnose… for a device Mercury cannot reach
#: (`device_v2.diagnose_unreachable`) draw the network model with NetBox's cables as the
#: netbox-cables reader holds them (C3166, C4557). This walk's networks are local, which hold
#: no cables, so it cannot see a cables read: tests/test_netbox_cables_reader.py holds both
#: routes asking NetBox nothing on a network that is on NetBox. Heartbeat windows
#: (`v2.heartbeat`) draws the heartbeat-plan reader's held plan (C3166: about 14 s of Loki and
#: Prometheus a load on the host before); this walk holds no plan, so
#: tests/test_heartbeat_remeasure.py (`TestTheHeldPlan`) counts that a load measures nothing.
#: A device's Overview (`device_v2.overview`) draws the device-overview reader's records, Intent
#: row and measured time (C3166: about 0.7 s of git and intent's render a load on the host
#: before); tests/test_device_overview_reader.py counts that a load and a redraw compute none.
#: A device's Performance tab (`device_v2.monitoring`) draws the device-folds reader's checks
#: (C3166: the device variable's listing and the panels that do not apply, 1 to 3 Grafana
#: queries a load before); tests/test_device_folds.py counts that a load asks Grafana nothing.
#: The walk reaches all five; the badge and Devices called nothing here before either, as the
#: measurement is switched off (C552), so tests/test_drained.py holds that, switched on, they
#: measure nothing on a request.
HELD_CONVERTED = ("device_v2.drained", "v2.devices", "v2.devices_table", "device_v2.neighbours",
                  "v2.history_remote", "v2.coverage", "v2.coverage_table",
                  "v2.monitoring_profile", "v2.monitoring_profile_table",
                  "v2.monitoring_profile_rows", "device_v2.monitored_by", "device_v2.netbox",
                  "v2.history_query_metric", "device_v2.diagnose_card",
                  "device_v2.diagnose_unreachable", "v2.heartbeat",
                  "device_v2.overview", "device_v2.monitoring")

#: The integrations are configured at their own names under `.invalid` (RFC 6761: nothing
#: resolves it), so a counted call names its service: grafana, loki, prometheus, netbox, kea.
_LINK = re.compile(r'\b(?:href|hx-get|data-panel-src)="(/v2/[^"#]*)"')
#: A bound on the requests, about 2.5x the 204 distinct ones measured on 2026-11-12.
MAX_REQUESTS = 510

_CACHE: dict = {}


class Counted(Exception):
    pass


def _install_counters(mp, calls: list) -> None:
    import requests

    from modules import attention, connection
    from modules.integrations import base
    import modules.netbox_client as nbc

    mp.setattr(base.IntegrationClient, "url",
               property(lambda self: f"http://{self.name or 'integration'}.invalid"))
    real_cfg = nbc.get_netbox_config
    mp.setattr(nbc, "get_netbox_config",
               lambda: dict(real_cfg(), url="http://netbox.invalid", token="t"))

    def http(self, method, url, *a, **k):
        host = urlsplit(str(url)).hostname or ""
        name = host[:-len(".invalid")] if host.endswith(".invalid") else f"http {host}"
        calls.append(name)
        raise requests.exceptions.ConnectionError(f"counted: {name} is not answering")
    mp.setattr(requests.Session, "request", http)

    def ssh(*_a, **_k):
        calls.append("ssh")
        raise Counted("counted: the device is not answering")
    for fn in ("open_ssh", "read_host_key", "open_pinned_transport"):
        mp.setattr(connection, fn, ssh)
    real_run = attention.run_source

    def computed(src):
        calls.append("needs attention computed")
        return real_run(src)
    mp.setattr(attention, "run_source", computed)


def _requests_of(html: str) -> list:
    return [unescape(u) for u in _LINK.findall(html)]


def _key(endpoint: str, url: str) -> tuple:
    """One request per endpoint and set of query keys (a filter's values render the same
    route's code)."""
    return endpoint, tuple(sorted({k for k, _v in parse_qsl(urlsplit(url).query)}))


def measure() -> dict:
    """``{"calls": {endpoint: [what it called]}, "requested": {endpoint: [urls]},
    "status": {url: code}}``, once per test process, on its own lab and MonkeyPatch, both
    undone before it returns."""
    if "measured" in _CACHE:
        return _CACHE["measured"]
    from werkzeug.exceptions import MethodNotAllowed, NotFound

    import app as A
    from modules import attention_store
    from modules.integrations import grafana
    from tests import interface_pages
    from tests.test_device_v2 import lab_setup

    real_grafana = grafana.GrafanaIntegration
    mp = pytest.MonkeyPatch()
    calls, by_endpoint, requested, status = [], {}, {}, {}
    try:
        interface_pages.as_a_verified_person(mp)
        mp.setattr(attention_store, "COMPUTE_ON_READ", False)
        with tempfile.TemporaryDirectory(prefix="nmas-page-waits-") as tmp:
            with contextlib.contextmanager(lab_setup)(pathlib.Path(tmp), mp) as lab:
                interface_pages.seed(lab, mp, tmp)
                interface_pages._sdn_connection("Lab", mp)
                # The real Grafana client (the lab's is a fake), configured, so a page that
                # reads Grafana on a request is counted as every other service is.
                mp.setattr(grafana, "GrafanaIntegration", real_grafana)
                _install_counters(mp, calls)
                adapter = A.app.url_map.bind("localhost")
                client = lab["client"]
                before = int((time.time() - 2 * 86400) * 1e9)
                todo = list(interface_pages.START) + [u.format(before=before)
                                                      for u in UNLINKED]
                seen = set()
                while todo:
                    url = todo.pop(0)
                    try:
                        endpoint, _args = adapter.match(urlsplit(url).path, method="GET")
                    except (NotFound, MethodNotAllowed):
                        continue
                    key = _key(endpoint, url)
                    if key in seen:
                        continue
                    seen.add(key)
                    assert len(seen) < MAX_REQUESTS, (
                        f"the walk reached {MAX_REQUESTS} requests, its bound (2.5x the 204 "
                        "measured 2026-11-12): a page that links without end, or a bound to "
                        "re-measure")
                    del calls[:]
                    r = client.get(url, headers={"Accept": "text/html"})
                    status[url] = r.status_code
                    by_endpoint.setdefault(endpoint, []).extend(calls)
                    requested.setdefault(endpoint, []).append(url)
                    if r.mimetype == "text/html":
                        todo += _requests_of(r.get_data(as_text=True))
    finally:
        mp.undo()
    _CACHE["measured"] = {"calls": by_endpoint, "requested": requested, "status": status}
    return _CACHE["measured"]


@pytest.fixture(scope="module")
def measured():
    return measure()


def _calling(m) -> dict:
    return {e: sorted(set(c)) for e, c in m["calls"].items() if c}


class TestTheWalk:
    def test_the_walk_reaches_the_population(self, measured):
        """Measured 2026-11-12: 204 distinct requests to 140 GET endpoints; the floors are
        about 80% of each."""
        assert sum(len(v) for v in measured["requested"].values()) >= 160
        assert len(measured["requested"]) >= 110
        for e in CONVERTED:
            assert e in measured["requested"], f"{e} was not requested"

    def test_the_counters_count_each_kind_of_call_out(self):
        """The control: each counter, installed as the walk installs it, counts a planted
        call of its kind (a Loki read through its client, NetBox's session, the SSH opener,
        Needs attention's computation)."""
        from modules import attention, connection
        from modules.integrations.loki import LokiIntegration
        import modules.netbox_client as nbc
        mp, calls = pytest.MonkeyPatch(), []
        try:
            _install_counters(mp, calls)
            assert LokiIntegration()._get("loki/api/v1/labels")["ok"] is False
            with pytest.raises(Exception):
                nbc._session_from_config(nbc.get_netbox_config()).get(
                    "http://netbox.invalid/api/status/")
            with pytest.raises(Counted):
                connection.read_host_key("2001:db8::7")
            attention.run_source(lambda: attention.source_result(
                "x", "X", read_at=0, took_ms=0, checked="a planted source"))
        finally:
            mp.undo()
        assert calls == ["loki", "netbox", "ssh", "needs attention computed"]


class TestNoPageWaits:
    def test_needs_attention_and_its_badge_call_nothing(self, measured):
        """Slice 1: the three routes read the background store, never a source."""
        for e in CONVERTED:
            assert not measured["calls"].get(e), (e, measured["calls"].get(e))

    def test_the_logs_tab_calls_nothing(self, measured):
        """Slice 2: the device's Logs tab, reached by the walk, draws the logs-tail reader's
        buffer; it called Loki four times a load before (three queries and the job's)."""
        assert "device_v2.logs" in measured["requested"], "the walk did not reach the Logs tab"
        assert not measured["calls"].get("device_v2.logs"), measured["calls"]["device_v2.logs"]

    def test_every_logs_part_is_reached_and_calls_nothing(self, measured):
        """C3202: slice 2's other three (the drift row's part, Syslog by device and its region
        with a device opened), asked as `UNLINKED` names them, draw the logs-tail reader's
        buffer and ask no source; the part reading older lines is reached too, declared in
        `LATER_PARTS`."""
        for e in LOGS_CONVERTED + tuple(LATER_PARTS):
            assert e in measured["requested"], f"the walk did not reach {e}"
        for e in LOGS_CONVERTED:
            assert not measured["calls"].get(e), (e, measured["calls"].get(e))

    def test_the_header_devices_and_neighbours_call_nothing(self, measured):
        """Slice 3's first piece: the four routes draw what the drained and adjacencies readers
        hold; the Neighbours tab asked Prometheus four times a load before."""
        for e in HELD_CONVERTED:
            assert e in measured["requested"], f"the walk did not reach {e}"
            assert not measured["calls"].get(e), (e, measured["calls"].get(e))

    def test_no_route_calls_out_unaccounted(self, measured):
        unaccounted = {e: c for e, c in _calling(measured).items()
                       if e not in NOT_YET_CONVERTED and e not in PRESSES
                       and e not in LATER_PARTS}
        assert not unaccounted, (
            "a GET route waits on a source on a request, and is on none of NOT_YET_CONVERTED, "
            "PRESSES or LATER_PARTS (C3166: read what the background holds, or name it a press "
            f"or a part asked after its page has drawn, with why): {unaccounted}")

    def test_the_list_only_shrinks(self):
        assert set(NOT_YET_CONVERTED) <= FROZEN, sorted(set(NOT_YET_CONVERTED) - FROZEN)
    def test_every_entry_says_why_and_is_a_route(self):
        import app as A
        gets = {r.endpoint for r in A.app.url_map.iter_rules() if "GET" in (r.methods or ())}
        for table in (NOT_YET_CONVERTED, PRESSES, LATER_PARTS):
            for e, why in table.items():
                assert len(why.split()) >= 4, e
                assert e in gets, f"{e} is not a GET route (a removed one leaves its list)"
        assert not set(NOT_YET_CONVERTED) & set(PRESSES)
        assert not set(LATER_PARTS) & (set(NOT_YET_CONVERTED) | set(PRESSES))
        assert not set(CONVERTED) & (set(NOT_YET_CONVERTED) | set(PRESSES))
        assert not set(LOGS_CONVERTED) & (set(NOT_YET_CONVERTED) | set(PRESSES))
        assert set(LOGS_CONVERTED) <= gets
        assert not set(HELD_CONVERTED) & (set(NOT_YET_CONVERTED) | set(PRESSES))
        assert set(HELD_CONVERTED) <= gets
        assert not set(INDEX_CONVERTED) & (set(NOT_YET_CONVERTED) | set(PRESSES))
        assert set(INDEX_CONVERTED) <= gets
