"""The pages a person navigates to, rendered, each with the scripts it loads.

**Not a test module.** The checks that ask a question of "the interface" (is every route
reached, does every request resolve, has every function a caller, is every GUI blueprint
called) read it from here, so there is one answer to what the interface is, and removing
today's pages (`/` and `/device/<ip>`, Phase 7's removals) changes the answer without
breaking a check (P7-19, 2026-10-15; they rendered `/` and `/device/<ip>` until then).

**v2, by property:** every full v2 page (a 200 `text/html` document) reached by following
`<a href>` links from Needs attention (`/v2/`) and from a device page, on test_device_v2's
lab, with a device that has a committed golden (r3) and one that has none (r9). A link counts
once per path and `tab`: a query's other parameters are a filter's, a range's or a query's
(History's saved queries alone are about a hundred), and render the same page's controls.
A page is new to the population the commit that links it, with nothing listed here.
Measured 2026-10-15: 119 pages, in about 3.5 s.

**Today's pages while they exist** (`TODAYS_PAGES`), each rendered with a device as it was
before (with no device the index's per-device loop renders nothing). Today's device page left
at 7.8 (2026-10-17, P7-22); the index is the one left. A page whose route is gone contributes nothing, and so does one that redirects
into v2 (`/` at cutover); any other answer is a failure, never a page quietly left out.

A pending device's page is reached by no link (a pending device is in no inventory), so the
walk starts at one too (`seed`, C1575, 2026-10-22): a device pending onboarding by out-of-band
ZTP with its console survey recorded, whose page draws the console card.

What it cannot see, stated: a v2 page reached only by a form or a script (a batch's Apply,
Re-apply, Bulk intent, a retired device's page), whose own references are in its template's
`url_for` and the shared scripts every page loads; and a link built by a script.
"""

import contextlib
import re
import tempfile
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit

from tests.js_source import loaded_scripts

#: The device the walk holds pending onboarding by out-of-band ZTP, its console surveyed
#: (`seed`), so a pending page and its console card are in the population (C1575).
PENDING = "edge9"
#: The plan run the walk holds going (`seed`, `_plan_running`): its record kept after its first
#: step, its job running.
PLAN_RUN, PLAN_JOB = "walk-plan-run", "walk-plan-job"
#: A running plan's page, as In progress's Open asks for it (the job's *page*,
#: `plan_engine.start`): no link reaches it, because In progress is drawn by a request, never a
#: page, and the plan's card is offered only in the toolbar assistant's answer.
PLAN_PAGE = f"/v2/plans/preview?list=Lab&plan=dhcp-reservation&run={PLAN_RUN}&job={PLAN_JOB}"
#: Where the walk starts: Needs attention, a device page in each golden state, a pending
#: device's page (no link reaches it: a pending device is in no inventory), and a running
#: plan's page (`PLAN_PAGE`).
START = ("/v2/", "/v2/device/r3", "/v2/device/r9", f"/v2/device/{PENDING}", PLAN_PAGE)
#: The query parameters that make a different page (a device or settings tab, the intent
#: editor open); any other parameter is a filter over the same page.
PAGE_PARAMS = ("tab", "edit")
#: A bound on the walk, about 2.5x the 119 pages measured (2026-10-15); reaching it fails.
MAX_PAGES = 300

#: Today's device for today's pages (route_references' fixture device since Stage 7.0).
FIXTURE_DEVICE = {"ip": "192.0.2.1", "hostname": "r1", "device_type": "cisco_ios",
                  "username": "admin", "password": "", "secret": ""}
#: Today's pages, until Phase 7 removes them (P7-27 the index; today's device page,
#: /device/<ip>, left at 7.8 on 2026-10-17, P7-22).
TODAYS_PAGES = ("/",)

_LINK = re.compile(r'<a\b[^>]*\bhref="(/v2/[^"#]*)"')
_CACHE: dict = {}


def _page_key(href: str) -> str:
    parts = urlsplit(unescape(href))
    keep = [(k, v) for k, v in parse_qsl(parts.query) if k in PAGE_PARAMS]
    return parts.path + ("?" + urlencode(keep) if keep else "")


def _is_document(response, body: str) -> bool:
    return (response.status_code == 200 and response.mimetype == "text/html"
            and "<html" in body[:600].lower())


def _walk(client) -> dict:
    todo, seen, pages = list(START), set(), {}
    while todo:
        url = todo.pop(0)
        if url in seen:
            continue
        seen.add(url)
        assert len(pages) < MAX_PAGES, (
            f"the walk reached {MAX_PAGES} pages, its bound (2.5x the 119 measured "
            "2026-10-15): a page that links without end, or a bound to re-measure")
        r = client.get(url, headers={"Accept": "text/html"})
        body = r.get_data(as_text=True)
        if not _is_document(r, body):
            assert url not in START, f"{url} did not render ({r.status_code})"
            continue
        pages[url] = body
        todo += [k for k in map(_page_key, _LINK.findall(body) + _slot_links(client, body))
                 if k not in seen]
    return pages


#: A starting slot (C3166): a region a page draws busy, asked once the page has drawn.
_SLOT = re.compile(r'<section\b[^>]*\baria-busy="true"[^>]*>')
_SLOT_GET = re.compile(r'\bhx-get="(/v2/[^"#]*)"')


def _slot_links(client, body: str) -> list:
    """The page links in what *body*'s starting slots answer: the page as the person sees it
    once it has drawn (C3166: Monitoring › Explore's metrics builder, whose saved queries and
    questions link pages no other page does, is drawn into its slot)."""
    out = []
    for tag in _SLOT.findall(body):
        got = _SLOT_GET.search(tag)
        if 'hx-trigger="load"' not in tag or not got:
            continue
        r = client.get(unescape(got.group(1)), headers={"HX-Request": "true",
                                                        "Accept": "text/html"})
        if r.status_code == 200 and r.mimetype == "text/html":
            out += _LINK.findall(r.get_data(as_text=True))
    return out


def _todays(app_module, monkeypatch, client) -> dict:
    from werkzeug.exceptions import MethodNotAllowed, NotFound

    monkeypatch.setattr(app_module, "load_saved_devices",
                        lambda *a, **k: [dict(FIXTURE_DEVICE)], raising=False)
    adapter = app_module.app.url_map.bind("localhost")
    out = {}
    for path in TODAYS_PAGES:
        try:
            adapter.match(path, method="GET")
        except (NotFound, MethodNotAllowed):
            continue                     # removed: nothing of it is the interface any more
        r = client.get(path, headers={"Accept": "text/html"})
        if r.status_code in (301, 302, 303, 307, 308):
            where = urlsplit(r.headers.get("Location", "")).path
            assert where.startswith("/v2/"), f"{path} redirects to {where!r}, not into v2"
            continue
        body = r.get_data(as_text=True)
        assert _is_document(r, body), f"{path} did not render ({r.status_code})"
        out[path] = body
    return out


def as_a_verified_person(mp) -> None:
    """The walk is a verified person's, whoever asks for it: a gated control is drawn only for
    a viewer who may use it (C738), and conftest's verified person is a FUNCTION-scoped
    fixture, absent when a module-scoped fixture builds the pages. Without this the editor's
    Edit was missing from the population exactly when the first caller was module-scoped
    (measured 2026-10-15: the intent editor's three references, present or absent by order)."""
    from modules import identity
    from tests.conftest import TEST_PERSON

    person = identity.Identity(actor=TEST_PERSON, email=TEST_PERSON, kind="person",
                               verified=True, outcome="ok", peer="198.51.100.7",
                               peer_trusted=True, header_present=True, verification="access")
    mp.setattr(identity, "identify", lambda _request: person)


def _commit_intent(repo: str, host: str) -> None:
    """*host*'s intent, extracted from its committed golden by the real parser and committed
    as an extraction is (test_profile_apply's lab does the same for r6): without it the
    Intent tab draws no editor, and the editor's references are not in the population."""
    from modules.nsot import hostvars
    from modules.nsot.parsers import get_parser
    from modules.nsot.repo import save_host_vars

    golden = open(f"{repo}/golden/{host}.cfg", encoding="utf-8").read()
    hv = get_parser("cisco_iosxe").parse(golden)
    hv["hostname"] = host           # the lab commits r2's real config as r3's golden
    hostvars.write_committed(repo, hv)
    out = save_host_vars("Lab", [host], actor="t", source="extraction")
    assert out["ok"], out


def _pending_surveyed(repo: str, mp, folder: str) -> None:
    """`PENDING`, onboarded and not yet reached, its console surveyed and found blank (C1575):
    recorded as Create records it (`manifest.upsert_device(pending=True)`, with the NetBox id
    onboarding keeps, committed as onboarding commits its manifest), and its survey in the
    console ZTP index, written by the product's own `_update_index` from a record as
    `survey_run` writes one: the shipped profile, and the verdict and MAC the product's own
    `verify_survey` reads from s5's captured console text (tests/fixtures/console): blank, its
    MAC unknown. The index is the walk's own file in *folder*, never the store's.

    Its address source is static, not ZTP: a ZTP device's page carries its stage's `fetch`,
    `lease` and `reservation`, which no template draws by name (C1219, measured 2026-10-22 by
    this device as ZTP), and the console card does not depend on it."""
    import os

    from modules.nsot import console_profiles as P
    from modules.nsot import console_ztp as Z
    from modules.nsot import manifest
    from modules.nsot.repo import save_manifest
    from tests.conftest import TEST_PERSON
    from tests.test_console_ztp import _hardware_summary, _real

    mp.setattr(Z, "index_path", lambda: os.path.join(folder, Z.INDEX))
    manifest.upsert_device(repo, manifest.identity_for(device_uid="walk-pending-edge9"),
                           PENDING, pending=True, address_source="static",
                           mgmt_ip="192.0.2.59", netbox_id=4101, platform="cisco_ios",
                           role="switch")
    kept = save_manifest("Lab", f"onboard: {PENDING} created", actor=TEST_PERSON,
                         source="onboard", devices=[PENDING])
    assert kept["ok"] and kept["commit"], kept
    prof = P.load("cisco_ios_switch")
    # A console path as `console_path.read_console_path` reads one: each part its id and name.
    path = {"console_port": {"id": 7, "name": "con 0"},
            "cable": {"id": 9, "label": "", "status": "connected"},
            "server_port": {"id": 5, "name": "port 5"}, "server": {"id": 2, "name": "cons-1"}}
    rec = Z._new_record(Z.KIND_SURVEY, {
        "list_name": "Lab", "device_id": 4101, "device": PENDING, "hash": "",
        "profile": {"name": prof.name, "version": prof.version, "sha256": prof.sha256},
        "path": path, "port_id": 5, "transport": ""}, TEST_PERSON, Z.VERIFIED, "")
    _wake, _enable, nvram = _real()
    v = Z.verify_survey("press_return", _hardware_summary().decode("ascii", "replace"),
                        nvram.decode("ascii", "replace"), prof)
    Z._finish(rec, None, outcome="surveyed", blank=v["result"].blank,
              found_signed_in=v["result"].found_signed_in, reasons=list(v["result"].reasons),
              startup_config_bytes=v["result"].startup_config_bytes, mac=v["mac"].value,
              mac_reason=v["mac"].reason)
    # s5's captured text: factory-blank (startup-config 0 bytes); its MAC unknown, as on s5.
    assert rec["blank"] is True, rec
    assert Z._update_index(rec) == ""


def seed(lab: dict, mp, folder: str) -> None:
    """What the walk's lab holds beyond test_device_v2's: r3's committed intent, the
    pending device `PENDING` with its console survey, and a plan run still going
    (`_plan_running`, whose page is `PLAN_PAGE`). tests/v2_context.py's measure seeds the
    same, from the same starts."""
    _commit_intent(lab["repo"], "r3")
    # The device-overview reader read after that commit, as the commit's wake runs it in the
    # product (C3166: the Overview draws what it holds; the lab's hooks are switched off).
    from tests.test_device_v2 import hold_checks, hold_overview
    hold_overview()
    # And the device-folds reader, whose Performance checks read r3's model and subscriptions.
    hold_checks()
    _pending_surveyed(lab["repo"], mp, folder)
    _loop_run("Lab", mp, folder)
    _plan_running("Lab", mp)


def _plan_running(network: str, mp) -> None:
    """A plan run on *network* still going (`PLAN_RUN`): its record as `plan_engine.run` keeps
    it once its first step has begun, and its job running in the job registry (`PLAN_JOB`), so
    `PLAN_PAGE` draws the running card on THE stepper, which asks for itself again as the run
    moves. The walk's own patches of the two reads, each falling through to the real one for
    any other run or job: no run starts and nothing is written."""
    from modules import plan_engine
    from modules.nsot import capture_job

    rec = {"id": PLAN_RUN, "key": plan_engine.KEY, "list": network, "plan": "dhcp-reservation",
           "title": "Reserve 192.0.2.150 for h5", "state": "running", "outcome": "running",
           "actor": "walk@example.invalid", "reason": "the printer needs a fixed address",
           "plan_steps": [{"n": 1, "kind": "dhcp-reservation", "state": "running",
                           "words": plan_engine.STEP_KINDS["dhcp-reservation"].words,
                           "words_said": ""}], "steps": []}
    record_of, get = plan_engine.record_of, capture_job.get
    mp.setattr(plan_engine, "record_of", lambda net, run: (
        dict(rec) if (net, run) == (network, PLAN_RUN) else record_of(net, run)))
    mp.setattr(capture_job, "get", lambda job: (
        {"job": PLAN_JOB, "state": "running", "list": network} if job == PLAN_JOB
        else get(job)))


def _sdn_connection(network: str, mp) -> None:
    """A controller connection on *network*, as Settings › SDN controllers stores one, so SDN
    › Flows draws its regions as on a network with a controller (Lab 9 B1's Analyse this
    network among them). The walk's own patch of the stored list, never a write: the store's
    guard refuses a test that creates a network's folder there (as `_loop_run` says). Nothing
    is read from it: no reader runs in the walk, so every SDN tab draws "not read yet". The
    interface walk's alone (`pages`): tests/v2_context.py's providers save their own."""
    from modules.sdn import connections as C
    from tests.fixtures.sdn.ryu_recorded import BASE_URL

    real = C._stored
    conn = {"name": "walk-ctl", "kind": "ryu", "url": BASE_URL}
    mp.setattr(C, "_stored", lambda net: [dict(conn)] if net == network else real(net))
    assert C.connections(network)["state"] == "ok", C.connections(network)
    # SDN › Apps' DHCP steering card (C2904) draws only on a network whose devices are
    # NetBox's (it reads the NSOT export); the walk's lab is a CSV inventory, so its card is
    # drawn as on a NetBox network, the real card's code over the lab's missing export (its
    # "can't compile" state), without moving the whole lab's inventory to NetBox.
    from modules import sdn_apps_page
    from modules.sdn import dhcp_steer

    mp.setattr(sdn_apps_page, "_dhcp_card",
               lambda net: dhcp_steer.view(dhcp_steer.card(net)))
    # Its Hosts found card (C2973) draws on such a network alone too, its controls only once a
    # comparison is stored: one new host, the store's own reading (`stored`) handed it.
    from modules.nsot import hosts_found as H
    from modules.readers import hosts_found as R

    home, kept = R.home, R.stored
    mp.setattr(R, "home", lambda net: "sdn" if net == network else home(net))
    host = {"mac": "02:00:00:00:00:09", "name": "web1", "addresses": ["192.0.2.50"],
            "link_local": [], "at": "edge1 Gi1/0/3", "since": "2026-12-20T00:00:00Z",
            "last_seen": "2026-12-20T00:00:00Z", "netbox_at": "", "why": ""}
    mp.setattr(R, "stored", lambda net, cached=None: {
        "state": "read", "why": "", "read_at": "2026-12-20T00:00:00Z",
        "endpoints_at": "2026-12-20T00:00:00Z", "counts": dict.fromkeys(H.GROUPS, 0) | {"new": 1},
        "groups": dict.fromkeys(H.GROUPS, ()) | {"new": [host]}}
        if net == network else kept(net, cached))


def _assistant_on(mp) -> None:
    """The Assistant turned on, as an installation that turned it on in Settings › AI does
    (a61bb071, the operator 2026-11-16: "hide it via a setting ... default off for now"): the
    toolbar's Assistant button and its panel are drawn only while it is on
    (`installation_settings.assistant_on`, base.html), so the walk draws them as such an
    installation sees them and the Assistant's routes are in the population. The walk's own
    patch of the one read, never a write to the settings file."""
    from modules import installation_settings

    mp.setattr(installation_settings, "assistant_on", lambda: True)


def _loop_run(network: str, mp, folder: str) -> None:
    """One run of the SDN loop in *network*'s log, as `start` and a pass write it, so SDN ›
    Responses draws its log panel with the run picker and Download log (C1971). The log is
    the walk's own file in *folder*, never the store's (the store's guard refuses a test that
    creates a network's folder there)."""
    import os

    from modules.sdn import loop

    mp.setattr(loop, "_path", lambda net, name: os.path.join(folder, f"sdn-{net}-{name}"))
    t0 = 1_790_000_000.0
    loop.say(network, "start", f"started by walk@example.invalid, every 10 s, as job "
                               f"{loop.job_id(network, t0)}", now=t0)
    loop.say(network, "detect", "nothing new", now=t0 + 6)


def pages() -> dict:
    """``{"v2": {url: html}, "todays": {url: html}}``, each page's HTML as served (its
    scripts are `scripts()`).

    Built once per test process, on its own lab and MonkeyPatch, both undone before it
    returns: the answer is text, and no caller's state is the lab's."""
    if "pages" in _CACHE:
        return _CACHE["pages"]
    import pytest

    import app as A
    from tests.test_device_v2 import lab_setup

    mp = pytest.MonkeyPatch()
    try:
        as_a_verified_person(mp)
        with tempfile.TemporaryDirectory(prefix="nmas-interface-") as tmp:
            import pathlib

            with contextlib.contextmanager(lab_setup)(pathlib.Path(tmp), mp) as lab:
                seed(lab, mp, tmp)
                _sdn_connection("Lab", mp)
                _assistant_on(mp)
                v2 = _walk(lab["client"])
                todays = _todays(A, mp, lab["client"])
    finally:
        mp.undo()
    _CACHE["pages"] = {"v2": v2, "todays": todays}
    return _CACHE["pages"]


def scripts(which=("v2", "todays")) -> dict:
    """``{path under static/js: text}``: the project's scripts the pages of *which* load, each
    once (v2's pages each load the same two dozen; appended per page, the corpus was 22 MB)."""
    out = {}
    for group in which:
        for html in pages()[group].values():
            out.update(loaded_scripts(html))
    return out


def corpus(which=("v2", "todays")) -> str:
    """Every page's HTML (v2's first, then today's), then each script those pages load, once,
    each in a ``<script>`` element as `with_loaded_scripts` appends it."""
    p = pages()
    html = [text for group in which for text in p[group].values()]
    return "\n".join(html + [f"<script>\n{s}\n</script>" for s in scripts(which).values()])


def v2_corpus() -> str:
    """v2's pages and the scripts they load: what is left when today's pages are gone."""
    return corpus(("v2",))
