"""Board fidelity shots (C650; the operator, 2026-10-10: "a screenshot of the page next to the
board, compared region by region"). Runs only when asked: `NMAS_BOARD_SHOTS=<out folder>` and
`NMAS_BOARDS_DIR=<a copy of the mockups canvas's project/ folder>` (the Artifact tool's read of
the canvas saves it), with the first canvas's project/ folder ("NMAS redesign mockups") copied
into its `redesign/`. Otherwise every test here skips, and the suite never needs the canvas.

For each board-built screen in `SCREENS`: the board's own `.dc.html` and the page as built, fed
from real captures, rendered in the same headless Firefox at the board's width and at phone
width, saved as PNGs side by side in name (`<screen>-board-1280.png`, `<screen>-page-1280.png`).
A person (or the agent) compares them region by region and writes the verdicts into
docs/fidelity/<screen>.md, with the hash of the templates compared: tests/test_board_fidelity.py
refuses a board-built screen whose templates changed since their record.
"""

import base64
import json
import functools
import http.server
import os
import threading
import time

import pytest
from tests.fake_clock import patch_clock

OUT = os.environ.get("NMAS_BOARD_SHOTS", "")
BOARDS = os.environ.get("NMAS_BOARDS_DIR", "")

# C3472: a page-only shot needs no boards folder; a shot beside its board is skipped without
# one, naming NMAS_BOARDS_DIR (`_Boards.url`).
pytestmark = [pytest.mark.skipif(not OUT,
                                 reason="board shots run only when asked (NMAS_BOARD_SHOTS, "
                                        "NMAS_BOARDS_DIR)"),
              # C1522: eleven shots write reader stores (topology-graph, dhcp, logs-summary);
              # each keeps them in its own folder.
              pytest.mark.usefixtures("reader_stores_in_tmp")]


def _full(b, path):
    """The whole page, not only the viewport (geckodriver's full-page screenshot)."""
    png = b._call("GET", f"/session/{b.session}/moz/screenshot/full")
    with open(path, "wb") as fh:
        fh.write(base64.b64decode(png))


class _Boards:
    """The board files served on loopback (a snap Firefox cannot read the host's /tmp); with
    no NMAS_BOARDS_DIR, nothing is served and a board asked for skips its test (C3472)."""

    server = None

    def __enter__(self):
        from tests.browser import free_port
        if not BOARDS:
            return self
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=BOARDS)
        handler.log_message = lambda *a, **k: None
        self.port = free_port()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", self.port), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def url(self, name):
        # A board the folder lacks would be shot as the server's 404 page and pass, so a
        # record could call a 404 its board (2026-10-26: QueryBuilderLogs3 and
        # QueryBuilderMetrics3 were missing from the copy, and two "compared again" paragraphs
        # rested on 404 shots). Refused here, naming the file.
        if not BOARDS:
            pytest.skip(f"board {name} is asked for and NMAS_BOARDS_DIR is not set: name a copy "
                        "of the canvas's project/ folder to shoot a page beside its board")
        path = os.path.join(BOARDS, name.split("?", 1)[0].split("#", 1)[0])
        if not os.path.isfile(path):
            raise AssertionError(f"board {name} is not in NMAS_BOARDS_DIR ({BOARDS}): a shot "
                                 "of it would be the server's 404 page; copy the canvas's "
                                 "project/ folder whole")
        return f"http://127.0.0.1:{self.port}/{name}"

    def __exit__(self, *exc):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()


def test_dhcp(tmp_path, monkeypatch):
    """C529's board A (DhcpNetwork, 1440) beside the DHCP page's tabs, fed by the DHCP reader's
    value built from the lab's Kea answers (tests/fixtures/kea/); or, as a walk, the reader's
    stored document as the host holds it (`NMAS_BOARD_DHCP_DOC`)."""
    from tests import browser
    from tests import test_dhcp_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    walked = os.environ.get("NMAS_BOARD_DHCP_DOC", "")
    if walked:
        from modules import reader_job
        with open(walked, encoding="utf-8") as fh:
            doc = json.load(fh)
        os.makedirs(os.path.dirname(reader_job.store_path("dhcp")), exist_ok=True)
        with open(reader_job.store_path("dhcp"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        import app as A
        with browser.Served(A.app) as served:
            for tab in ("sub", "lea", "res"):
                _shoot(f"dhcp-walk-{tab}", "", lambda w, t=tab: f"/v2/dhcp?list=Lab&tab={t}",
                       served, widths=((1440, 1.0), (390, 2.0)))
        return
    value = T._value()
    T._store(value)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("dhcp-sub", "DhcpNetwork.dc.html", lambda w: "/v2/dhcp?list=Lab", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        # Board C's table (C529 step 3), as it reads after the subnet move: s1's committed
        # intent beside Kea's options, and every subnet Mercury's (ZTP's its own posture).
        value["intent"] = dict(T._s1_intent(), error="")
        value["families"]["dhcp4"]["held"] = {"10": "mercury", "20": "mercury", "255": "ztp"}
        value["families"]["dhcp6"]["held"] = {"10": "mercury", "20": "mercury", "30": "mercury"}
        # Board C's revision (C709): a pool says what it is for under its range, or that
        # Edit… adds a description.
        for fam, prefix in (("dhcp4", "10.10.10.0/24"), ("dhcp6", "2001:db8:10::/64")):
            sub = next((x for x in value["families"][fam]["subnets"] if x["prefix"] == prefix),
                       None)
            if sub:
                sub["pool_notes"] = ["lab hosts, VLAN 10"] * len(sub.get("pools") or [])
        T._store(value)
        _shoot("dhcp-sub-c", "DhcpSubnets.dc.html", lambda w: "/v2/dhcp?list=Lab", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("dhcp-sub-c-edit", "", lambda w: "/v2/dhcp/subnet?list=Lab&family=IPv4&id=10",
               served, widths=((1440, 1.0), (390, 2.0)))
        T._store(T._value())
        for tab in ("lea", "res", "exc"):
            _shoot(f"dhcp-{tab}", "", lambda w, t=tab: f"/v2/dhcp?list=Lab&tab={t}", served,
                   widths=((1440, 1.0), (390, 2.0)))


def test_sdn(tmp_path, monkeypatch):
    """PHASE8_PLAN 17.1 S11: SDN › Controllers beside board SdnControllers (1440), SDN › Flows
    beside SdnFlows (1440), both at phone width beside SdnPhone (390), and Settings ›
    Integrations' SDN controllers card beside SdnSettings (1440), on tests/test_sdn_v2.py's lab:
    Default's `lab-controller` answered by Ryu 4.34's captured answers through the real driver
    (one switch, `s1`, nine flows: the controller's own, Mercury's meter flow as recorded, a
    drop flow in Mercury's range with no record, and an IPv6 drop recorded and never
    installed), and `branch-controller` at another address answering nothing (refused), read
    twice by the SDN reader. Its Edit card and a Test's answer are shot too."""
    from tests import browser
    from tests.test_sdn_connections import make_networks
    from tests.test_sdn_v2 import BASE, WITH_PEER, Captured, Down, T0, make_lab, store_read

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.sdn import connections as C

    lab = make_lab(make_networks(tmp_path, monkeypatch), monkeypatch)

    class ByUrl:
        """The capture for `lab-controller`'s URL, a refusal for any other."""

        def __init__(self):
            self.ok, self.down = Captured(), Down("http://192.0.2.20:8080")
            self.sent = []

        def request(self, method, url, **kwargs):
            return (self.ok if url.startswith(BASE) else self.down).request(method, url,
                                                                             **kwargs)

    lab["sessions"]["session"] = ByUrl()
    C.save_connection("Default", {"name": "branch-controller", "kind": "ryu",
                                  "url": "http://192.0.2.20:8080"}, actor="op@example.com")
    store_read(clock=lambda: time.time() - 760)
    store_read(clock=lambda: time.time() - 18)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("sdn-controllers", "SdnControllers.dc.html", lambda w: "/v2/sdn?list=Default",
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("sdn-flows", "SdnFlows.dc.html", lambda w: "/v2/sdn/flows?list=Default",
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("sdn-phone", "SdnPhone.dc.html", lambda w: "/v2/sdn?list=Default", served,
               widths=((390, 2.0),))
        _shoot("sdn-settings", "SdnSettings.dc.html",
               lambda w: "/v2/settings/network/Default?tab=integrations", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("sdn-settings-edit", "",
               lambda w: "/v2/settings/network/Default/sdn/edit/lab-controller", served,
               widths=((1440, 1.0), (390, 2.0)))
        # PHASE8_PLAN 17.1 S8 to S10: SDN › Responses beside SdnResponses (1440), one scan
        # awaiting a person (the detection's words as the lab's run wrote them, 2026-10-27)
        # and a loop log line.
        from modules.sdn import loop as LP
        from modules.sdn import incidents as INC
        shot_det = {
            "key": "k-shot", "rule": "scan", "title": "SDN scan", "network": "Default",
            "connection": "lab-controller", "dpid": 1, "dpid_hex": "0000000000000001",
            "source": "192.0.2.1", "targets": ["192.0.2.3"], "confidence": "high",
            "words": "192.0.2.1 reached 229 distinct destination ports on switch "
                     "0000000000000001 (lab-controller) in the last 60 s, at or above the "
                     "threshold of 20 (sdn_scan_ports)"}
        # C1999: the scan one incident, its response at the ingress (s1, where the captured
        # topology lists 192.0.2.1's host on port 1) and two more switches seen also; a flood
        # from an IPv6 source on one switch, its ingress not told (the topology not read).
        also = [dict(shot_det, key=f"k-shot-{n}", dpid=n, dpid_hex=f"{n:016x}",
                     words=f"192.0.2.1 reached 214 distinct destination ports on switch "
                           f"{n:016x} (lab-controller) in the last 60 s") for n in (2, 3)]
        shot_row = LP.propose("Default", shot_det, "drop_source", "low",
                              why="HITL: a person confirms each response",
                              incident=INC.record(
                                  dict(INC.group([shot_det] + also, {
                                      "sdn_scan_window_seconds": 60})[0]),
                                  {"detection": shot_det, "known": True, "port": 1,
                                   "words": "the ingress switch is 0000000000000001: the "
                                            "controller's topology (read 20 s ago) lists "
                                            "192.0.2.1's host on its port 1"}))
        flood = dict(shot_det, key="k-shot-flood", rule="flood", title="SDN flood",
                     source="2001:db8:8::3", dpid=2, dpid_hex="0000000000000002",
                     words="port 1 of switch 0000000000000002 (lab-controller) received 912 "
                           "packets a second, at or above 5x its baseline of 12 (60), for 30 s")
        flood_row = LP.propose("Default", flood, "rate_limit_source", "low",
                   why="HITL: a person confirms each response",
                   incident=INC.record(INC.group([flood], {"sdn_flood_window_seconds": 30})[0],
                                       INC.ingress("Default", INC.group(
                                           [flood], {"sdn_flood_window_seconds": 30})[0],
                                           {"state": "could not read",
                                            "why": "the SDN reader has not read this network "
                                                   "yet"})))
        LP.say("Default", "detect", "scan from 192.0.2.1 on 0000000000000001")
        LP.say("Default", "incident", "SDN scan from 192.0.2.1 seen on 3 switches (within 60 "
                                      "s, the scan rule's own window): one incident, one AI "
                                      "call, one response")
        _shoot("sdn-responses", "SdnResponses.dc.html",
               lambda w: f"/v2/sdn/responses?list=Default&incident={shot_row['id']}", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        # C1999's three fidelity shots: the flood's incident opened, its ingress not told (the
        # topology not read); the table filtered by a search; and Needs attention with the
        # incidents, one row per incident, never per detection.
        _shoot("sdn-responses-ingress-unknown", "SdnResponses.dc.html",
               lambda w: f"/v2/sdn/responses?list=Default&incident={flood_row['id']}", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("sdn-responses-filtered", "SdnResponses.dc.html",
               lambda w: "/v2/sdn/responses?list=Default&q=2001%3Adb8%3A8%3A%3A3", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("sdn-attention-incident", "", lambda w: "/v2/", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))

        # C2003: the page past its promise with no redraw (its stale moment set in the past,
        # as 90 s with no announcement leaves it), nothing open: the note with Reload, beside
        # SdnResponses' states section.
        def stale(b):
            b.wait_for("return !!window.htmx && !document.querySelector('.htmx-request')", 15)
            b.js("document.querySelector('#sdn .stale-note').setAttribute('data-stale-at', "
                 "'2020-01-01T00:00:00Z'); return 1")
            b.wait_for("return !document.querySelector('#sdn .stale-note').hidden", 5)
        _shoot("sdn-responses-stale", "SdnResponses.dc.html",
               lambda w: "/v2/sdn/responses?list=Default", served,
               widths=((1440, 1.0), (390, 2.0)), act=stale)

        # C2001: the response's preview opened in place, then the SDN announcement arriving:
        # the redraw held, said on the card with Show it now. No board draws the hold (the
        # card itself is SdnResponse's, compared when a shot of it is taken).
        def held(b):
            b.wait_for("return !!window.htmx && !document.querySelector('.htmx-request')", 15)
            b.js("document.querySelector('form[hx-post*=\"/response/" + shot_row["id"]
                 + "/preview\"] button[type=submit]').click(); return 1")
            b.wait_for(f"return !!document.querySelector('#sdn-rp-{shot_row['id']} "
                       "input[name=hash]')", 15)
            b.js("document.body.dispatchEvent(new CustomEvent('nmas:sdn')); return 1")
            b.wait_for(f"return !!document.querySelector('#sdn-rp-{shot_row['id']} "
                       ".held-note')", 15)
        opened = f"/v2/sdn/responses?list=Default&incident={shot_row['id']}"
        _shoot("sdn-responses-held", "", lambda w: opened, served,
               widths=((1440, 1.0), (390, 2.0)), act=held)

        # C2003 with C2001: held as above, then past its promise: the note says newer data is
        # waiting, held for the card, and offers no Reload (it would close the card).
        def stale_held(b):
            held(b)
            stale(b)
        _shoot("sdn-responses-stale-held", "SdnResponses.dc.html",
               lambda w: opened, served, widths=((1440, 1.0),), act=stale_held)
        # S-HR (C2238, PHASE8_PLAN 17.8): a High packet rate watched (192.0.2.2 on s2's port 2,
        # 1,240 packets a second from L2-only flows), opened, and the flood above marked as
        # begun as one, beside board S-HR.
        rate = dict(shot_det, key="k-shot-rate", rule="high_rate", title="SDN high packet rate",
                    source="192.0.2.2", dpid=2, dpid_hex="0000000000000002", port=2,
                    confidence="lower", targets=[],
                    confidence_why="flows match only Ethernet fields and the switch port: "
                                   "they cannot show a per-port scan",
                    measurement={"what": "packets received a second", "value": 1240.0,
                                 "unit": "pps", "sample_s": 5.0},
                    threshold={"what": "the high packet rate threshold", "value": 100,
                               "unit": "pps", "setting": "sdn_scan_fallback_pps"},
                    words="port 2 of switch 0000000000000002 (lab-controller) received 1240 "
                          "packets a second over 5.0 s, at or above the high packet rate "
                          "threshold of 100 (sdn_scan_fallback_pps); lower confidence, not "
                          "called a scan or a flood")
        inc = INC.group([rate], {"sdn_flood_window_seconds": 30})[0]
        watch = LP.watch("Default", rate, {
            "key": inc["key"], "rule": "high_rate", "source": "192.0.2.2",
            "window_s": 30, "window_setting": "sdn_flood_window_seconds",
            "window_words": inc["window"]["words"], "seen_also": []})
        flood_row = next(r for r in LP.awaiting("Default")["rows"]
                         if r["detection"]["key"] == "k-shot-flood")
        LP.began("Default", flood_row["id"], dict(watch, at=LP._iso(time.time() - 210)))
        _shoot("sdn-responses-watching", "SdnHighRate.dc.html",
               lambda w: f"/v2/sdn/responses?list=Default&incident={watch['id']}", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        # C2009: the shot above is a network not marked (Turn AUTO on drawn disabled with its
        # reason); this one is AUTO turned on while marked lab, then the network marked
        # production: the Mode card says AUTO is suspended. No board draws a stage.
        from modules.sdn import modes as MD
        from tests.test_sdn_modes_loop import approve_rules
        # AUTO answers only the rules approved for it (C2013), each with its dry run (C2014).
        approve_rules("Default")
        MD.set_stage("Default", "lab", actor="op@example.com", actor_verified="access",
                     reason="the lab's network")
        MD.turn_on("Default", actor="op@example.com", actor_verified="access",
                   reason="lab 8 run", until=time.time() + 3600)
        MD.set_stage("Default", "production", actor="op@example.com", actor_verified="access",
                     reason="now carries real traffic")
        _shoot("sdn-responses-suspended", "", lambda w: "/v2/sdn/responses?list=Default",
               served, widths=((1440, 1.0), (390, 2.0)))
        # C2018: a response lost from s1 (a drop of 192.0.2.1 recorded two minutes ago for
        # 600 s and not in the captured table, as after the switch's restart), read again:
        # Flows draws it Not in force with its Re-apply…, beside SdnFlows.
        from modules.sdn import flow_intent as F
        F.record_installed("Default", connection="lab-controller", flow={
            "dpid": 1, "table_id": 0, "priority": 300, "cookie": F.mercury_cookie(0x77),
            "idle_timeout": 0, "hard_timeout": 600, "actions": [],
            "match": {"eth_type": 0x0800, "ipv4_src": "192.0.2.1"}}, actor="op@example.com",
            response={"kind": "response", "action": "drop_source", "risk": "low",
                      "operation": "sdnop-20261028T005000Z-shot",
                      "detection": {"rule": "scan", "source": "192.0.2.1",
                                    "words": "192.0.2.1 reached 229 distinct destination "
                                             "ports"}}, at=time.time() - 120)
        store_read(clock=lambda: time.time() - 2)
        _shoot("sdn-flows-lost", "SdnFlows.dc.html", lambda w: "/v2/sdn/flows?list=Default",
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        # C2077: the scan answered again (the awaiting response above confirmed by a person,
        # a newer drop of 192.0.2.1 recorded 30 s ago for 600 s and installed on s1, so the
        # capture's table carries it), read again: Flows draws the lost drop Answered, naming
        # the newer response, with no Re-apply…, beside SdnFlows' revised s2.
        op2 = "sdnop-20261028T005930Z-shot2"
        cookie2 = F.mercury_cookie(0x78)
        F.record_installed("Default", connection="lab-controller", flow={
            "dpid": 1, "table_id": 0, "priority": 300, "cookie": cookie2,
            "idle_timeout": 0, "hard_timeout": 600, "actions": [],
            "match": {"eth_type": 0x0800, "ipv4_src": "192.0.2.1"}}, actor="op@example.com",
            response={"kind": "response", "action": "drop_source", "risk": "low",
                      "operation": op2,
                      "detection": {"rule": "scan", "source": "192.0.2.1",
                                    "words": "192.0.2.1 reached 231 distinct destination "
                                             "ports"}}, at=time.time() - 30)
        LP.resolve("Default", shot_row["id"], "confirmed", actor="op@example.com",
                   operation=op2)
        table = json.loads(next(e for e in WITH_PEER if e["path"] == "/stats/flow/1")
                           ["body"])["1"]
        lab["sessions"]["session"].ok.flows = table + [{
            "priority": 300, "cookie": cookie2, "idle_timeout": 0, "hard_timeout": 600,
            "byte_count": 174720, "duration_sec": 30, "duration_nsec": 0,
            "packet_count": 2912, "length": 80, "flags": 0, "actions": [],
            "match": {"dl_type": 2048, "nw_src": "192.0.2.1"}, "table_id": 0}]
        store_read(clock=lambda: time.time() - 1)
        drawn = A.app.test_client().get("/v2/sdn/flows?list=Default").get_data(as_text=True)
        assert 'class="small sdn-answered"' in drawn and 'class="sdn-lost"' not in drawn, \
            "the shot's data draws the lost drop answered, or the shot would show another state"
        _shoot("sdn-flows-answered", "SdnFlows.dc.html",
               lambda w: "/v2/sdn/flows?list=Default", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    assert T0, "the lab's flow intent was recorded at T0"


from tests.test_settings_ai_v2 import ai as settings_ai  # noqa: E402,F401 (its world)
from tests.test_settings_v2 import networks  # noqa: E402,F401 (the world's store)


def test_settings_ai(settings_ai, monkeypatch):
    """Board AI3 (SettingsAi, 1440) beside Settings › Installation › AI on Branch, with the fake
    feature on (turned on through the real route) and `sdn_classify` off; then Turn on… pressed
    on `sdn_classify` (its frequency unknown: no detection in the test's alert history) beside
    board AI3b (SettingsAiOn, 1440), and its refusal for a day cap over the installation's.
    tests/test_settings_ai_v2.py's world: hosted AI allowed, a $1.50 day cap, and its key
    stored, as the board draws it (C2155: the card reads `secrets_store`, which the world's
    `gateway._api_key` patch did not reach, so the shot drew "not set")."""
    from modules import secrets_store
    from tests import browser
    from tests.browser import Browser
    from tests.test_settings_ai_v2 import _turn_on

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    monkeypatch.setattr(secrets_store, "is_set", lambda key: key == "anthropic_api_key")
    _turn_on(settings_ai)
    page = "/v2/settings/installation?tab=ai&network=Branch"
    import app as A
    card = settings_ai.client.get(page).get_data(as_text=True)
    card = card[card.index('id="card-ai"'):]
    assert '<span class="badge badge-neutral">set</span>' in card[:card.index("</section>")], \
        "the shot's world stores the key, as the board draws it"
    with browser.Served(A.app) as served:
        _shoot("settings-ai", "SettingsAi.dc.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        with _Boards() as boards:
            for width, scale in ((1440, 1.0), (390, 2.0)):
                prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
                with Browser(prefs=prefs) as b:
                    b._call("POST", f"/session/{b.session}/window/rect",
                            {"width": width, "height": 1000})
                    if width >= 480:
                        b.go(boards.url("SettingsAiOn.dc.html"))
                        _full(b, os.path.join(OUT, f"settings-ai-on-board-{width}.png"))
                    b.go(served.url(page))
                    if width < 480:
                        b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                             f"document.body.style.maxWidth = '{width}px'; return 1")
                    b.js("document.querySelector('#bg-sdn_classify a.btn').click(); return 1")
                    b.wait_for("return !!document.querySelector('#bg-sdn_classify .ai-est')")
                    _full(b, os.path.join(OUT, f"settings-ai-on-page-{width}.png"))
                    b.js("var f = document.querySelector('#bg-sdn_classify form');"
                         "f.querySelector('[name=day_cap_usd]').value = '8.00';"
                         "f.querySelector('[name=month_cap_usd]').value = '10.00';"
                         "f.querySelector('[name=accept]').checked = true;"
                         "f.querySelector('button[type=submit]').click(); return 1")
                    b.wait_for("return !!document.querySelector('#bg-sdn_classify "
                               ".notice-danger')")
                    _full(b, os.path.join(OUT, f"settings-ai-on-refused-page-{width}.png"))


from tests.test_ai_feedback import fb as ai_feedback_world  # noqa: E402,F401 (its world)


def test_ai_feedback(ai_feedback_world):
    """Board FB (AiFeedback, 1440) beside Settings › Installation › AI's Answers said wrong, on
    tests/test_ai_feedback.py's world: the walk's person's No through the control, another
    person's Yes and a second No planted; the page shot, then the newest row opened (its call,
    the others on it, Accept into a case draft… and Dismiss…)."""
    import json as _json

    from tests import browser
    from modules.ai import feedback

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    w = ai_feedback_world
    assert w.client.post("/v2/ai/feedback/answer/ai-0000000000000001",
                         data={"verdict": "no", "why": "conclusion",
                               "words": "the errors began with the host's CPU on r2 and r4"},
                         headers={"HX-Request": "true"}).status_code == 200
    with open(feedback._path(), "a", encoding="utf-8") as fh:
        for row in ({"kind": "verdict", "id": "fb-yes", "call_id": "ai-0000000000000001",
                     "task": "explain", "verdict": "yes", "why": "", "words": "",
                     "actor": "sam@example.com", "at": "2026-10-28T11:00:00Z"},
                    {"kind": "verdict", "id": "fb-ask", "call_id": "ai-0000000000000002",
                     "task": "nl_query", "verdict": "no", "why": "missed",
                     "words": "I asked for r3 only; it filled every router.",
                     "actor": "sam@example.com", "at": "2026-10-28T11:40:00Z"}):
            fh.write(_json.dumps(row) + "\n")
    page = "/v2/settings/installation?tab=ai"

    def open_first(b):
        b.js("document.querySelector('#ai-feedback details.ai-fb-row:last-of-type summary')"
             ".click(); return 1")
        b.wait_for("return !!document.querySelector('#ai-feedback .ai-fb-acts')")
    import app as A
    with browser.Served(A.app) as served:
        _shoot("ai-feedback", "AiFeedback.dc.html", lambda _w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("ai-feedback-open", "", lambda _w: page, served,
               widths=((1440, 1.0), (390, 2.0)), act=open_first)


def test_change_record(tmp_path, monkeypatch):
    """Board CR (ChangeRecordDraft, 1440) beside a device's deploy preview with its change record
    drafted (PHASE8_PLAN 16.11 item 3), on tests/test_ai_change_record.py's world (r2's real
    capture: `lldp run` and a dangerous `shutdown` on GigabitEthernet3 to send; the provider's
    planted answer): the card opened as Plan a deploy… opens it with the reason typed, Draft a
    change record pressed in the page; then the residue line ticked for removal, so the card is
    planned again with another program and the draft is stale."""
    from tests import browser
    from tests.test_ai_change_record import REASON, deploy_world

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    deploy_world(monkeypatch, tmp_path)
    _device_boards([("change-record", "ChangeRecordDraft.dc.html", 1440, 1.0),
                    ("change-record", "ChangeRecordDraft.dc.html", 390, 2.0)])
    card = f"/v2/device/r2/deploy?back=overview&dz::0={REASON}"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as d:
                d.open("/v2/device/r2?list=Lab")
                d.swap(card, f"{_DEVICE_CARD} && "
                             "!!document.querySelector('button[data-op=\"change-record\"]')")
                _full(d.b, os.path.join(OUT, f"change-record-offered-page-{width}.png"))
                d.b.js("document.querySelector('button[data-op=\"change-record\"]').click(); "
                       "return 1")
                d.until("!!document.querySelector('#change-record .cr-doc')")
                _full(d.b, os.path.join(OUT, f"change-record-page-{width}.png"))
                d.b.js("var r = document.querySelector('#deploy-form input[name=\"rm\"]'); "
                       "r.click(); return 1")
                d.until("!!document.querySelector('#change-record .cr-stale')")
                _full(d.b, os.path.join(OUT, f"change-record-stale-page-{width}.png"))


def test_ai_spend(settings_ai, monkeypatch):
    """Boards AI1 (AiChip, 1440) and AI2 (AiSpendPanel, 1440) beside the top bar's AI chip and
    the spend panel it opens, on Settings › AI's page, in tests/test_settings_ai_v2.py's world
    (hosted AI allowed, a $1.50 day cap) with a key set: the fake feature on for Branch through
    the real route, and today $0.80 spent (53%, amber) by the viewer's press, another person's,
    an evaluation run and the feature. Then the chip red (80%), with no day cap, AI off, and the
    record unreadable, page shots only (the board draws each as a case)."""
    import datetime

    from modules import secrets_store
    from modules.ai import calls
    from modules.settings_schema import write_settings
    from tests import browser
    from tests.conftest import TEST_PERSON
    from tests.test_settings_ai_v2 import _turn_on

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    monkeypatch.setattr(secrets_store, "is_set", lambda key: key == "anthropic_api_key")
    _turn_on(settings_ai)

    def spent(cost, actor, trigger):
        at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        assert calls.record({"id": calls.new_id(), "at": at, "feature": "connection_check",
                             "actor": actor, "model": "m", "verdict": "ok", "cost_usd": cost,
                             "trigger": trigger})["recorded"]
    spent(0.38, TEST_PERSON, {"kind": "person", "by": TEST_PERSON})
    spent(0.20, "ops@example.com", {"kind": "person", "by": "ops@example.com"})
    spent(0.14, "evaluation:ex-202610280534", {"kind": "evaluation", "run": "ex-202610280534"})
    spent(0.08, "job:j1", {"kind": "background", "feature": "fake_loop", "job": "j1",
                           "network": "branch", "finding": {"kind": "detection", "id": "d"}})
    page = "/v2/settings/installation?tab=ai&network=Branch"
    chip = "document.querySelector('#nmas-ai .ai-chip[data-state]')"

    def opened(b):
        b.wait_for(f"return !!{chip}", 10)
        b.js("document.querySelector('#nmas-ai').click(); return 1")
        b.wait_for("return !!document.querySelector('#nmas-ai-panel .ai-head')", 10)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("ai-chip", "AiChip.dc.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), settled=chip)
        _shoot("ai-spend", "AiSpendPanel.dc.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=opened)
        # C2056: Needs attention's AI spend row (53% of the day cap, a warning) beside AI2's
        # second region (its board is ai-spend-board-*), and its Open the spend panel pressed.
        row = "document.querySelector('[data-attention-row^=\"ai_spend:day_cap:\"]')"

        def from_the_row(b):
            b.wait_for(f"return !!{row}", 15)
            b.js(f"{row}.querySelector('[data-ai-open]').click(); return 1")
            b.wait_for("return !!document.querySelector('#nmas-ai-panel .ai-head')", 10)
        _shoot("ai-attention", "", lambda w: "/v2/", served,
               widths=((1440, 1.0), (390, 2.0)), act=from_the_row)
        # C2123 (the operator's report, 176 evaluation runs listed by name): with 176 runs
        # today ($0.176 in all, the chip still amber) the panel draws one Evaluations line and
        # fits the window, page shots only (revised AI2 draws the line).
        for i in range(176):
            spent(0.001, f"evaluation:ex-{i:04d}", {"kind": "evaluation", "run": f"ex-{i:04d}"})
        _shoot("ai-spend-many-runs", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), act=opened)
        spent(0.45, "ops@example.com", {"kind": "person", "by": "ops@example.com"})
        _shoot("ai-chip-red", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), settled=chip)
        assert write_settings({"ai_cap_usd_per_day": None})["ok"]
        _shoot("ai-chip-no-cap", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), settled=chip)
        # C2084: the provider's workspace usage limit held (its refusal of 2026-10-28, the
        # clock before its moment): the chip red, the panel's note and Needs attention's row,
        # page shots only (no board draws the state).
        from modules.ai import anthropic_adapter, provider_limit
        before = datetime.datetime(2026, 10, 28, 12, tzinfo=datetime.timezone.utc).timestamp()
        monkeypatch.setattr(provider_limit, "clock", lambda: before)
        provider_limit.record(anthropic_adapter.WorkspaceLimit(
            "HTTP 400", until="2026-11-01T00:00:00Z", status=400,
            said="invalid_request_error: You have reached your specified workspace API usage "
                 "limits. You will regain access on 2026-11-01 at 00:00 UTC."),
            call_id="ai-shot", feature="explain")
        _shoot("ai-chip-unavailable", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), settled=chip)
        _shoot("ai-spend-unavailable", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), act=opened)
        limit_row = "document.querySelector('[data-attention-row=\"ai_spend:workspace_limit\"]')"
        _shoot("ai-attention-unavailable", "", lambda w: "/v2/", served,
               widths=((1440, 1.0), (390, 2.0)), settled=limit_row)
        assert provider_limit.clear(before + 1, call_id="ai-shot")
        monkeypatch.setattr(calls, "rows_since", lambda start: {
            "state": "unreadable", "rows": [], "error": "records database: connection refused"})
        _shoot("ai-spend-unreadable", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), act=opened)
        monkeypatch.setattr(secrets_store, "is_set", lambda key: False)
        _shoot("ai-chip-off", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), settled=chip)


def test_history_ai_gaps(settings_ai, monkeypatch):
    """C1780: History › AI calls's What the answers lacked beside board ai-context-gaps
    (docs/boards/ai-context-gaps.html, copied into NMAS_BOARDS_DIR; A at 1280, C at 390), in
    Settings › AI's world with a key set: three calls with needs rounds through the real record
    (`calls.record`, `calls.record_use` as `needs.run` writes it), one of them a need refused,
    the fold opened by its summary."""
    import datetime

    from modules import secrets_store
    from modules.ai import calls
    from tests import browser
    from tests.conftest import TEST_PERSON

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    monkeypatch.setattr(secrets_store, "is_set", lambda key: key == "anthropic_api_key")
    now = datetime.datetime.now(datetime.timezone.utc)
    found, missed = "fulfilled", "unfulfilled"
    rounds = (("explain", [("interface_state", found), ("interface_state", found)]),
              ("nl_query", [("neighbour", found), ("neighbour", missed)]),
              ("explain", [("endpoint_location", missed), ("route", missed)]))
    for n, (feature, needs) in enumerate(rounds):
        cid = calls.new_id()
        at = (now - datetime.timedelta(minutes=10 * n)).strftime("%Y-%m-%dT%H:%M:%SZ")
        assert calls.record({"id": cid, "at": at, "feature": feature, "actor": TEST_PERSON,
                             "trigger": {"kind": "person", "by": TEST_PERSON},
                             "network": "default", "model": "m", "verdict": "ok",
                             "cost_usd": 0.004})["recorded"]
        calls.record_use(cid, "needs round", actor=TEST_PERSON,
                         needs=[{"kind": k, "subject": "r1 Gi1", "state": s, "why": ""}
                                for k, s in needs]
                         + ([{"refused": "need 2: the kind 'arp' is not one Mercury looks up"}]
                            if n == 2 else []))
    fold = "document.querySelector('#hist-ai-gaps')"

    def opened(b):
        b.js("document.querySelector('.hist-ai-gaps > summary').click(); return 1")
        b.wait_for(f"return !!{fold} && {fold}.textContent.includes('asked for more context')",
                   15)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-ai-gaps", "ai-context-gaps.html", lambda w: "/v2/history?kind=ai_calls",
               served, widths=((1280, 1.0), (390, 2.0)), act=opened)


def test_onboard_discovered(tmp_path, monkeypatch):
    """Board L (ZtpDiscovery, 1440) beside Onboard devices › Discovered, fed the discovery
    reader's value with all three groups (tests/test_onboard_discovered_v2.py's), and a Pick's
    Add device card opened in place."""
    from tests import browser
    from tests import test_onboard_discovered_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    patch_clock(monkeypatch, "modules.discovery_page", now=lambda: T.NOW)
    T.store(T.value())
    import app as A
    with browser.Served(A.app) as served:
        _shoot("onboard-discovered", "ZtpDiscovery.dc.html",
               lambda w: "/v2/onboard/discovered?list=Lab", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))


def test_dhcp_reserve(tmp_path, monkeypatch):
    """C529 step 2's board B (DhcpReserve, 1440) beside the Reservations tab's card: board B's
    three operations as previews (Edit h2's MAC, Add an IPv6 address for h1, Remove h3's) and
    its refusal, against the lab's Kea answers with each subnet's file of Mercury's, and an
    Add's result in place."""
    import json as _json

    from tests import browser
    from tests import test_dhcp_v2 as T
    from tests.test_dhcp_reservations import FakeKea as KeaFiles

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import dhcp_reservations as R
    from modules.nsot import ztp
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    nmas = tmp_path / "nmas"
    nmas.mkdir()
    files, mains = {}, {}
    for family, svc, ids in (("IPv4", "dhcp4", (10, 20, 255)), ("IPv6", "dhcp6", (10, 20, 30))):
        main = str(tmp_path / f"kea-{svc}.conf")
        for sid in ids:
            files[(svc, sid)] = R.fragment(main, family, sid)
            entries = []
            if (svc, sid) == ("dhcp4", 20):
                entries = [{"hw-address": "aa:c1:ab:3e:11:70", "ip-address": "10.10.20.101",
                            "hostname": "h2"}]
            if (svc, sid) == ("dhcp4", 10):
                entries = [{"hw-address": "aa:c1:ab:b0:85:65", "ip-address": "10.10.10.102",
                            "hostname": "h3"}]
            with open(files[(svc, sid)], "w", encoding="utf-8") as fh:
                _json.dump(entries, fh)
        with open(main, "w", encoding="utf-8") as fh:
            fh.write("\n".join(R.directive(files[(svc, sid)]) for sid in ids))
        mains[family] = main
    kea = KeaFiles(files)
    monkeypatch.setattr(R, "main_config", lambda list_name, family: mains[family])
    monkeypatch.setattr(R, "_ztp_fragment", lambda list_name: files[("dhcp4", 255)])
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: kea)
    monkeypatch.setattr(ztp, "_run_kea_test", lambda path, program="kea-dhcp4": (True, "ok"))
    T._store(T._value(kea=kea))
    from urllib.parse import urlencode
    asks = {
        "edit": {"op": "edit", "family": "IPv4", "subnet": "20", "key": "hw-address",
                 "identity": "aa:c1:ab:5d:20:9e", "address": "10.10.20.101",
                 "was": "hw-address=aa:c1:ab:3e:11:70"},
        "add": {"op": "add", "where": "IPv6:10", "key": "duid",
                "identity": "00:03:00:01:aa:c1:ab:99:f6:e2", "address": "2001:db8:10::101",
                "hostname": "h1"},
        "remove": {"op": "remove", "family": "IPv4", "subnet": "10",
                   "was": "hw-address=aa:c1:ab:b0:85:65"},
        "refused": {"op": "add", "where": "IPv4:20", "key": "hw-address",
                    "identity": "aa:c1:ab:77:02:10", "address": "10.10.20.101",
                    "hostname": "h5"},
    }
    import app as A
    with browser.Served(A.app) as served:
        for i, (name, ask) in enumerate(asks.items()):
            _shoot(f"dhcp-reserve-{name}", "DhcpReserve.dc.html" if i == 0 else "",
                   lambda w, a=ask: "/v2/dhcp/reservation?" + urlencode(dict(a, list="Lab")),
                   served, widths=((1440, 1.0), (390, 2.0)))


def test_sdn_apps(tmp_path, monkeypatch):
    """P6: SDN › Apps beside board controller-app-deploy (docs/boards/controller-app-deploy.html,
    copied into NMAS_BOARDS_DIR; artboards A to L on one page), on Default with
    `deploy_op.Sources` faked at its seam (tests/test_controller_deploy_op.py's `FakeSources`:
    one controller, `ctl`, and a code repository with of_versions 1.0.0 and 1.1.0 Published),
    after one deploy confirmed through the real routes: the tab at rest (A) at 1440, 1280 and
    390; the app's page (B); the plan opened from it by a click (C) at 1440 and 390; a drifted
    controller (J); the receipt (H)."""
    import re
    from html import unescape

    from tests import browser
    from tests.test_controller_deploy_op import ALL_BACK_TWO, HEADER, FakeSources
    from tests.test_sdn_apps_v2 import as_recorded
    from tests.test_sdn_connections import make_networks

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import controller_deploy_receipts as deploy_receipts
    from modules.apps import deploy_op
    from modules.nsot import capture_job

    make_networks(tmp_path, monkeypatch)
    src = FakeSources(tmp_path / "src")
    monkeypatch.setattr(deploy_op, "SOURCES", src)
    import app as A
    client = A.app.test_client()
    from tests.test_sdn_apps_v2 import through_preview
    html = through_preview(client, {
        "list": "Default", "controller": "ctl", "set": "of_versions=1.0.0"}).get_data(
            as_text=True)
    form = {m.group(1): unescape(m.group(2)) for m in re.finditer(
        r'<input type="hidden" name="([a-z]+)" value="([^"]*)"', html)}
    src.reads = [ALL_BACK_TWO]
    started = client.post("/v2/sdn/apps/confirm", data={
        k: form[k] for k in ("list", "controller", "set", "hash", "parts")})
    job = re.search(r"/v2/sdn/apps/run/([0-9a-f]+)", started.get_data(as_text=True)).group(1)
    assert capture_job.wait(job, 60)
    as_recorded(src)
    rid = deploy_receipts.read("Default")["rows"][0]["id"]

    def open_plan(b):
        b.js("document.querySelector('.apps-versions input[value=\"1.1.0\"]').click(); "
             "return 1")
        b.wait_for("return !!document.querySelector('form.apps-act button:not([disabled])')")
        b.js("document.querySelector('form.apps-act button').click(); return 1")
        b.wait_for("return !!document.querySelector('.apps-op-preview')")

    board = "controller-app-deploy.html"
    with browser.Served(A.app) as served:
        _shoot("sdn-apps", board, lambda w: "/v2/sdn/apps?list=Default", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("sdn-apps-app", "",
               lambda w: "/v2/sdn/apps?list=Default&app=of_versions&controller=ctl", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("sdn-apps-plan", "",
               lambda w: "/v2/sdn/apps?list=Default&app=of_versions&controller=ctl", served,
               widths=((1440, 1.0), (390, 2.0)), act=open_plan)
        _shoot("sdn-apps-receipt", "", lambda w: f"/v2/sdn/apps?list=Default&receipt={rid}",
               served, widths=((1440, 1.0),))
        recorded = src.controller_read
        src.controller_read = lambda n, c: dict(recorded(n, c),
                                                cat=f"{HEADER}\n[Service]\nUser=ryu\n")
        _shoot("sdn-apps-drift", "", lambda w: "/v2/sdn/apps?list=Default", served,
               widths=((1440, 1.0), (390, 2.0)))


from tests.test_openflow_vendor import net, netmiko_fake  # noqa: E402,F401 (the switches' lab)
from tests.test_sdn_switches_v2 import tab as switches_tab  # noqa: E402,F401 (its world)


def test_sdn_switches(switches_tab):
    """C2911: SDN › Switches beside board lab9-sdn A (docs/boards/lab9-sdn.html, copied into
    NMAS_BOARDS_DIR; artboards A to I on one page) at 1440, 1280 and 390, on
    tests/test_sdn_switches_v2.py's lab: the lab's NSOT export committed, the controller
    listing one Arista, OVS's datapath 3 and one datapath no switch carries, a verified and a
    rolled-back configuration recorded; and at 1440 and 390 with the rolled-back switch's row
    opened, as the board draws one switch's detail."""
    from tests import browser
    from tests.test_openflow_vendor import DPIDS, LIST
    from tests.test_sdn_switches_v2 import _record

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    _record("arista-sw1", "verified", switches_tab["sha"], f"{DPIDS['arista-sw1']:016x}")
    _record("procurve-sw", "rolled_back", switches_tab["sha"])

    def open_row(b):
        b.js("document.querySelector('details[data-keep=\"of-procurve-sw\"]').open = true; "
             "return 1")

    page = f"/v2/sdn/switches?list={LIST}"
    drawn = A.app.test_client().get(page).get_data(as_text=True)
    assert 'data-switch="procurve-sw"' in drawn and "rolled back" in drawn, \
        "the shot's data draws the rolled-back switch, or the shot would show another state"
    with browser.Served(A.app) as served:
        _shoot("sdn-switches", "lab9-sdn.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("sdn-switches-open", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)), act=open_row)
    # The tab is drawn from stored reads: shooting it opened no session to any switch.
    assert switches_tab["opened"] == [] and switches_tab["ctl"].reads == 0


from tests.test_hosts_found_v2 import ui as hosts_ui  # noqa: E402,F401 (its world)
from tests.test_hosts_op import world  # noqa: E402,F401 (the NetBox `ui` builds on)


def test_sdn_hosts(hosts_ui):  # noqa: F811 (the fixture)
    """C2973: SDN › Apps' Hosts found card at 1280 and 390 (its board is text: no file to shoot
    beside it), on tests/test_hosts_op.py's NetBox: at rest with New and Moved opened, and the
    preview of adding two hosts with one unticked."""
    from tests import browser
    from tests import test_hosts_found_v2 as V

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    V.confirm(hosts_ui, V.preview(hosts_ui))
    hosts_ui["nb"].seed("dcim/interfaces", {"id": 106, "name": "GigabitEthernet1/0/6",
                                            "device": {"id": 1, "name": "edge1"}})
    hosts_ui["endpoints"] = [
        V.seen(port="GigabitEthernet1/0/5"),
        V.seen(V.MAC2, port="GigabitEthernet1/0/4", addresses=["192.0.2.60", "fe80::60"]),
        V.seen("02:00:00:00:00:0b", port="GigabitEthernet1/0/6",
               addresses=["192.0.2.61", "2001:db8::61"]),
        V.seen("02:00:00:00:00:0c", port="Gi9/9", addresses=[]),
        V.seen("00:00:5e:00:01:01", port="GigabitEthernet1/0/3", addresses=[])]
    V.compare(hosts_ui)
    drawn = hosts_ui["client"].get("/v2/sdn/apps?list=Default").get_data(as_text=True)
    assert "Add 2 hosts to NetBox…" in drawn and "Update its cable…" in drawn, drawn[:600]

    def opened(b):
        b.js("document.querySelectorAll('#hosts-found details.hosts-group').forEach(d => "
             "{ d.open = ['new', 'moved', 'left_out'].includes(d.dataset.key); }); return 1")

    def previewed(b):
        b.click("#hosts-found form.apps-act button")
        b.wait_for("return !!document.querySelector('#hosts-found input[name=hash]')", 20)
        b.js("document.querySelectorAll('#hosts-found input[type=checkbox]')[1].click()")
        b.wait_for("return document.querySelector('#hosts-found h2').textContent === "
                   "'Add 1 host to NetBox'", 20)
    with browser.Served(A.app) as served:
        _shoot("sdn-hosts", "", lambda w: "/v2/sdn/apps?list=Default", served, act=opened)
        _shoot("sdn-hosts-preview", "", lambda w: "/v2/sdn/apps?list=Default", served,
               act=previewed)
    assert len(V.made(hosts_ui["nb"], "dcim/devices")) == 1, "a shot writes nothing to NetBox"


def test_netbox_hosts(hosts_ui, monkeypatch):  # noqa: F811 (the fixture)
    """C2973, Phase 2: the same card on Source of truth › NetBox, for a network with no
    controller, at 1280 and 390: at rest with New opened, one host named for its maker."""
    from tests import browser
    from tests import test_hosts_found_v2 as V

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A
    monkeypatch.setattr(V.C, "connections", lambda n: {"state": "none", "connections": []})
    hosts_ui["endpoints"].append(V.seen("f4:8e:38:00:00:03", port="GigabitEthernet1/0/4",
                                        addresses=["192.0.2.60", "2001:db8::60"]))
    V.compare(hosts_ui)
    drawn = hosts_ui["client"].get("/v2/netbox?list=Default").get_data(as_text=True)
    assert "Add 2 hosts to NetBox…" in drawn and "Dell Inc." in drawn, drawn[-900:]

    def opened(b):
        b.js("document.querySelector('#hosts-found details.hosts-group').open = true; return 1")
        # The group's MACs are the page's first text in the mono face: blank until it loads.
        b.js("document.fonts.load('400 14px \"IBM Plex Mono\"'); return 1")
        b.wait_for("return Array.from(document.fonts).some(f => f.family.includes('Mono')"
                   " && f.weight === '400' && f.status === 'loaded')", 20)
    with browser.Served(A.app) as served:
        _shoot("netbox-hosts", "", lambda w: "/v2/netbox?list=Default", served, act=opened)
    assert not hosts_ui["nb"].posts, "a shot writes nothing to NetBox"


def test_sdn_analyse(tmp_path, monkeypatch):
    """C2914: SDN › Flows' Analyse this network beside board lab9-sdn I (docs/boards/
    lab9-sdn.html, copied into NMAS_BOARDS_DIR; artboards A to I on one page) at 1440, 1280 and
    390, on tests/test_sdn_analyst.py's world built here (hosted AI allowed with a day cap, one
    Ryu connection answered by the lab's recorded Ryu, a fake provider): one collection kept,
    three planted issues (one the answer finds, one it misses, one outside the collection), and
    one answer with a finding that cites the collection and one the check drops."""
    import types

    from modules.ai import anthropic_adapter, calls, gateway, triggers
    from modules.sdn import analyst as AN
    from modules.sdn import connections as C
    from modules.settings_schema import write_settings
    from tests import browser
    from tests import test_sdn_analyst as T
    from tests.ai_person import PERSON, pressed_by
    from tests.test_sdn_connections import make_networks

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    folder = make_networks(tmp_path, monkeypatch)
    assert write_settings({"ai_hosted": {"by": PERSON, "at": "2026-11-09T00:00:00Z",
                                         "reason": "the lab's proof of concept"},
                           "ai_cap_usd_per_day": 1.50})["ok"]
    assert C.save_connection(T.NET, {"name": "ctl-1", "kind": "ryu", "url": T.BASE_URL},
                             actor="op@example.com")["ok"]
    monkeypatch.setattr(gateway, "_api_key", lambda: T.KEY)
    monkeypatch.setattr(calls, "_path", lambda: str(folder / "ai_calls.jsonl"))
    reply = T.answer(T.finding([f"port:ctl-1:{T.OVS3}:3"]),
                     T.finding(["drop:never:sent"], "low", "an uncited drop claim"))
    sent = []

    def send(body, key, **_kw):
        sent.append(body)
        return anthropic_adapter.Reply(
            status=200, body={"content": [{"type": "text", "text": json.dumps(reply)}],
                              "stop_reason": "end_turn",
                              "usage": {"input_tokens": 6000, "output_tokens": 400}},
            attempts=1, latency_s=0.1)

    got, _session = T.collect(links=True)
    snap = AN.build_snapshot(T.NET, got, by=PERSON)
    AN.save_snapshot(T.NET, snap)
    for name, evidence in (("OVS 3's port 3 pulled", f"port:ctl-1:{T.OVS3}:3"),
                           ("A stale drop", f"drop:ctl-1:{T.OVS3}:*"),
                           ("Not in the collection", "flow:ctl-9:*")):
        assert AN.add_planted(T.NET, name, evidence, actor=PERSON)["ok"]
    with pressed_by(PERSON):
        assert AN.analyse(T.NET, snap["id"], actor=PERSON, trigger=triggers.person(PERSON),
                          send=send)["ok"]
    import app as A
    page = f"/v2/sdn/flows?list={T.NET}"
    drawn = A.app.test_client().get(page).get_data(as_text=True)
    assert 'id="sdn-analyse"' in drawn and "OVS 3&#39;s port 3 pulled" in drawn, \
        "the shot's data draws the answer and the sheet, or the shot would show another state"
    with browser.Served(A.app) as served:
        _shoot("sdn-analyse", "lab9-sdn.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    # One answer, asked once: drawing the page asked the provider nothing more.
    assert len(sent) == 1 and (AN.view(T.NET)["found"], AN.view(T.NET)["missed"]) == (1, 2)


def test_sdn_analyse_tools(tmp_path, monkeypatch):
    """C2952: SDN › Flows' Analyse with the trace tool card beside board lab9-sdn I (its "I
    (B4):" regions; docs/boards/lab9-sdn.html) at 1440, 1280 and 390, answered: on
    tests/test_sdn_analyst_tools.py's world built here (hosted AI allowed with a day cap, the
    device-state class on, one Ryu connection answered by the lab's recorded Ryu and its planted
    host table, a fake provider), one planted issue, Analyse this network's answer, then the
    trace tool's two passes, the first asking one trace, so the card draws its findings, its
    tool calls and the comparison on the same snapshot."""
    from html import unescape

    from modules.ai import calls, egress_classes, gateway, triggers
    from modules.ai import sdn_analyst_tools as AT
    from modules.sdn import analyst as AN
    from modules.sdn import connections as C
    from modules.settings_schema import write_settings
    from tests import browser
    from tests import test_sdn_analyst as T
    from tests import test_sdn_analyst_tools as TT
    from tests.ai_person import PERSON, pressed_by
    from tests.test_sdn_connections import make_networks

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    folder = make_networks(tmp_path, monkeypatch)
    assert write_settings({"ai_hosted": {"by": PERSON, "at": "2026-11-09T00:00:00Z",
                                         "reason": "the lab's proof of concept"},
                           "ai_cap_usd_per_day": 1.50})["ok"]
    assert C.save_connection(T.NET, {"name": "ctl-1", "kind": "ryu", "url": T.BASE_URL},
                             actor="op@example.com")["ok"]
    got = egress_classes.turn_on_device_state(T.NET, "the lab's analyst reads its flows",
                                              actor=PERSON, actor_verified="access",
                                              person=True)
    assert got.get("ok") is not False, got
    monkeypatch.setattr(gateway, "_api_key", lambda: T.KEY)
    monkeypatch.setattr(calls, "_path", lambda: str(folder / "ai_calls.jsonl"))
    script, sent = [], []

    def send(body, key, **_kw):
        sent.append(body)
        return TT.reply(script.pop(0))

    snap, _session = TT.collected_snapshot()
    port = f"port:ctl-1:{T.OVS3}:3"
    assert AN.add_planted(T.NET, "OVS 3's port 3 pulled", port, actor=PERSON)["ok"]
    script[:] = [{"findings": [T.finding([port])]},
                 {"findings": [], "reads": [
                     TT.ask("trace", src="2001:db8::10", dst="2001:db8::20", proto="icmp")]},
                 {"findings": [T.finding([port], "high", "Port 3 on OVS 3 is down, traced")]}]
    with pressed_by(PERSON):
        assert AN.analyse(T.NET, snap["id"], actor=PERSON, trigger=triggers.person(PERSON),
                          send=send)["ok"]
        assert AT.analyse(T.NET, snap["id"], actor=PERSON, trigger=triggers.person(PERSON),
                          send=send)["ok"]
    import app as A
    page = f"/v2/sdn/flows?list={T.NET}"
    drawn = unescape(A.app.test_client().get(page).get_data(as_text=True))
    assert ("With the trace tool: 1 finding" in drawn and "read:1 trace(" in drawn
            and "Without tools (B1)" in drawn), \
        "the shot's data draws the trace tool's answer, its tool calls and the comparison"
    with browser.Served(A.app) as served:
        _shoot("sdn-analyse-tools", "lab9-sdn.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    # Three answers, each asked once: drawing the page asked the provider nothing more.
    assert len(sent) == 3 and not script


def test_sdn_links_and_caps(tmp_path, monkeypatch):
    """C2941: SDN › Responses' board F regions (docs/boards/lab9-sdn.html; the link card, the
    capability matrix and the loop's run-for bound) at 1440, 1280 and 390, planted as the v2
    walk's provider plants them (tests/v2_context.py `_sdn_links_and_caps`): a link down whose
    hosts behind it are IPv4 and IPv6, its AUTO verify kept (rerouted), a second link card under
    HITL with no verify yet; and the matrix read through the real driver from the lab's recorded
    Ryu (the Arista: every column not read) and the harness's recording."""
    from modules.sdn import capability as CAP
    from modules.sdn import closed_loop as CL
    from modules.sdn import link_failure as LF
    from tests import browser
    from tests.fixtures.sdn.ryu_recorded import HARNESS, RecordedRyu
    from tests.test_sdn_connections import make_networks

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    make_networks(tmp_path, monkeypatch)
    net = "Default"
    d = {"key": "lk-shot", "rule": "link_down", "network": net, "connection": "lab9-ryu",
         "dpid": 3, "dpid_hex": "0000000000000003", "port": 2, "confidence": "high",
         "at": "2026-11-06T20:00:00Z", "words": "link 0000000000000003 port 2 (eno3) to "
         "0000000000000004 port 2 (eno3) (lab9-ryu) is down",
         "link": {"key": "k", "how": "down", "since": "2026-11-06T20:00:00Z", "ends": [
             {"dpid": 3, "dpid_hex": "0000000000000003", "port_no": 2, "name": "eno3"},
             {"dpid": 4, "dpid_hex": "0000000000000004", "port_no": 2, "name": "eno3"}]},
         "affected": [{"address": "198.51.100.11", "mac": "02:00:00:00:00:01",
                       "dpid_hex": "0000000000000003", "port_no": 1},
                      {"address": "2001:db8:9::2", "mac": "02:00:00:00:00:02",
                       "dpid_hex": "0000000000000004", "port_no": 1}]}
    row = LF.open_down(net, d, mode="auto", why="AUTO until 21:00 UTC")
    LF.record_verify(net, row["id"], {"outcome": "rerouted", "final": True, "words": (
        "rerouted: all 2 host pairs delivered on paths that avoid the link"),
        "pairs": [{"source": "198.51.100.11", "destination": "198.51.100.12",
                   "state": "delivered", "words": "Delivered: 0000000000000003 (in 1, "
                   "out 1) → 0000000000000004 (in 1, out 3)", "dpids": []}],
        "checked": 1, "total": 2, "read_at": "2026-11-06T20:00:30Z"},
        actor="Mercury (AUTO)")
    LF.open_down(net, dict(d, key="lk-shot-2", affected=[]), mode="hitl",
                 why="HITL: the default")
    recorded = {"lab9-ryu": RecordedRyu(), "harness": RecordedRyu(HARNESS)}
    monkeypatch.setattr(CL, "_connections", lambda n: {"state": "ok", "error": "", "connections": [
        {"name": name} for name in recorded]})
    monkeypatch.setattr(CL, "_driver", lambda n, name: {"ok": True,
                                                        "driver": recorded[name].driver()})
    assert CAP.read(net)["ok"]
    import app as A
    page = f"/v2/sdn/responses?list={net}"
    drawn = A.app.test_client().get(page).get_data(as_text=True)
    assert ("Link failures" in drawn and "What each switch can do" in drawn
            and "run for" in drawn), \
        "the shot's data draws the link cards, the matrix and the run-for bound"
    with browser.Served(A.app) as served:
        _shoot("sdn-links-caps", "lab9-sdn.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))


def test_history_export(tmp_path, monkeypatch):
    """C2947: History › Export beside board lab9-sdn H (docs/boards/lab9-sdn.html) at 1440, 1280
    and 390, on tests/test_history_export.py's page built here (test_device_v2's lab, its record
    of AI calls in the test's folder: a person's call and a background job's on Lab, today; the
    viewer keeping UTC): the tab as it opens (Lab, the last seven days) and Every network."""
    from tests import browser
    from tests import test_device_v2 as D
    from tests import test_history_export as HE

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    HE._days_of_the_run.__wrapped__()       # its days as this test begins (CI #2618)
    lab_ = D.lab_setup(tmp_path, monkeypatch)
    page = HE.page.__wrapped__(next(lab_), tmp_path, monkeypatch)
    opened = "/v2/history?tab=export&list=Lab"
    every = f"/v2/history?tab=export&list=Lab&network=*&start={HE.TODAY}&end={HE.TODAY}"
    _r, html = D._get(page, opened)
    assert "AI calls and cost" in html and "1 call · " in html, \
        "the shot's data draws Lab's one call, or the shot would show another state"
    _r, html = D._get(page, every)
    assert "2 calls · $0.0120" in html, "Every network draws both calls"
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-export", "lab9-sdn.html", lambda w: opened, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("history-export-every", "", lambda w: every, served,
               widths=((1440, 1.0), (390, 2.0)))


def test_diagnose(tmp_path, monkeypatch):
    """C2583: Diagnose…'s card on r3 beside board H's artboards I and J
    (docs/boards/heal-to-intent.html) at 1280 and 390, on test_device_v2's lab with the fleet's
    real intent (tests/test_heal_diagnose.py `fleet`, as the v2 walk's `_diagnose` provider
    reads it): the card as it opens (each adjacency offered, the reads on both ends), then Run
    the diagnosis pressed and its job's card drawn with the route test's recorded diagnosis
    (tests/test_heal_diagnose_v2.py `FAKE`)."""
    from modules.heal import diagnose as DG
    from tests import browser
    from tests import test_device_v2 as D
    from tests import test_heal_diagnose as T
    from tests.test_heal_diagnose_v2 import FAKE

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = D.lab_setup(tmp_path, monkeypatch)
    lab = next(lab_)
    model, intents = T.fleet()
    monkeypatch.setattr(DG, "_sources", lambda network, model_=None, intents_=None,
                        held=False: (model, intents))
    monkeypatch.setattr(DG, "run", lambda network, runbook, target, actor: dict(FAKE))
    page = "/v2/device/r3?op=diagnose&list=Lab"
    _r, html = D._get(lab, page)
    assert 'name="fingerprint"' in html and "Run the diagnosis" in html, \
        "the shot's data draws the card offering a run, or the shot would show another state"

    def ran(b):
        b.js("document.querySelector('button[data-op=\"diagnose\"]').click(); return 1")
        for _ in range(150):
            if b.js("return document.body.textContent.indexOf('Diagnosis:') >= 0"):
                return
            time.sleep(0.1)
        raise AssertionError("the diagnosis was not drawn within 15 s")
    import app as A
    with browser.Served(A.app) as served:
        _shoot("diagnose", "heal-to-intent.html", lambda w: page, served,
               widths=((1280, 1.0), (390, 2.0)), settled="document.querySelector('"
               "button[data-op=\"diagnose\"]')")
        _shoot("diagnose-ran", "", lambda w: page, served, widths=((1280, 1.0), (390, 2.0)),
               settled="document.querySelector('button[data-op=\"diagnose\"]')",
               act=ran)


def test_nsot_export(tmp_path, monkeypatch):
    """C2858: SDN › Apps' NSOT export card beside board nsot-export (docs/boards/nsot-export.html)
    at 1440, 1280 and 390, on tests/test_nsot_export_op.py's lab (Default read from NetBox's Lab
    9 records by a fake client): none committed; Export from NetBox… pressed, its preview drawn
    in the card's place; and committed (the preview confirmed as a verified person through the
    operation, as that file's tests confirm it), the card reading it back."""
    from tests import browser
    from tests import test_nsot_export_op as NX
    from tests.test_sdn_connections import make_networks

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    NX.lab.__wrapped__(make_networks(tmp_path, monkeypatch), monkeypatch)
    page = f"/v2/sdn/apps?list={NX.NET}"
    html = NX._client().get(page).get_data(as_text=True)
    assert 'id="nsot-export"' in html and "none committed" in html, \
        "the shot's data draws the card with none committed, or the shot would show another state"

    def preview(b):
        b.js("document.querySelector('button[data-op=\"nsot-export\"]').click(); return 1")
        b.wait_for("return !!document.querySelector('.export-confirm')", 30)

    def at_rest(b):
        # C4695: every section of the tab at rest has no box, DHCP steering's too.
        boxed = b.js("return Array.prototype.filter.call(document.querySelectorAll("
                     "'#nsot-export, #dhcp-steering'), function (s) {"
                     " return getComputedStyle(s).borderLeftWidth !== '0px'; })"
                     ".map(function (s) { return s.id; });")
        assert boxed == [], f"boxed at rest: {boxed}"
    import app as A
    with browser.Served(A.app) as served:
        _shoot("nsot-export", "nsot-export.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=at_rest)
        _shoot("nsot-export-preview", "", lambda w: page, served, act=preview)
        _p, done = NX._commit()
        assert done["outcome"] == "committed", done
        _shoot("nsot-export-committed", "", lambda w: page, served)


def test_code_repository(tmp_path, monkeypatch):
    """C2858: Settings › Default › Network's Code repository card beside board code-repository
    (docs/boards/code-repository.html) at 1440, 1280 and 390, on tests/test_coderepo.py's lab
    and code repository (one app folder, of_versions 1.0.0): none set; and set and fetched (the
    location saved and Fetch now pressed through the routes, as tests/test_code_repo_v2.py does),
    the card saying what it registered."""
    from tests import browser
    from tests import test_coderepo as CR
    from modules import coderepo as R

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    CR.lab.__wrapped__(tmp_path, monkeypatch)
    code = CR.code.__wrapped__(tmp_path)
    page = "/v2/settings/network/Default?tab=network"
    import app as A
    html = A.app.test_client().get(page).get_data(as_text=True)
    assert 'id="code-repo-card"' in html and ">none set<" in html, \
        "the shot's data draws the card with none set, or the shot would show another state"
    with browser.Served(A.app) as served:
        _shoot("code-repo", "code-repository.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        R.set_location("Default", str(code), "", actor="op@example.invalid",
                       actor_verified="access-assertion")
        r = A.app.test_client().post("/v2/settings/network/Default/code-repository/fetch")
        assert r.status_code == 200 and "of_versions 1.0.0 registered" in r.get_data(as_text=True)
        _shoot("code-repo-fetched", "", lambda w: page, served,
               widths=((1440, 1.0), (390, 2.0)))


def _shoot(name, board_file, page_url_for, served, widths=((1280, 1.0), (390, 2.0)),
           settled="", act=None):
    """*act*: a function of the browser run once the page has loaded, before the shot (a
    click-driven state: a card opened in place, an announcement held)."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as boards:
        for width, scale in widths:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                if board_file:
                    b.go(boards.url(board_file))
                    _full(b, os.path.join(OUT, f"{name}-board-{width}.png"))
                b.go(served.url(page_url_for(width)))
                if settled:
                    # A page that draws after it loads (a chart reading its data): shot once
                    # *settled* (a JS expression) is true, at most 10 s.
                    for _ in range(100):
                        if b.js(f"return !!({settled})"):
                            break
                        time.sleep(0.1)
                if act:
                    act(b)
                if width < 480:
                    # Firefox's narrowest window is 488 CSS px wide; a phone is narrower. The
                    # media queries are the same below 700, so the page is held to the phone's
                    # width as a column (through the CSSOM, which the strict CSP allows).
                    b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                         f"document.body.style.maxWidth = '{width}px'; return 1")
                _full(b, os.path.join(OUT, f"{name}-page-{width}.png"))
                if width < 480:
                    # The phone's first screen as well: what a person sees before scrolling.
                    png = b._call("GET", f"/session/{b.session}/screenshot")
                    with open(os.path.join(OUT, f"{name}-page-{width}-first.png"), "wb") as fh:
                        fh.write(base64.b64decode(png))


def test_logs(tmp_path, monkeypatch):
    """C652's board C (AskLogs, 1440) beside the Logs view, fed by the logs reader's value built
    from the real captures (tests/test_logs_v2's fixtures), 120 days, r4 opened to its lines."""
    from types import SimpleNamespace

    from tests import browser
    from tests import test_logs_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), T.MANAGED)])
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    patch_clock(monkeypatch, "modules.logs_page", now=lambda: T.NOW)
    lines = T._fx("lines_r4.json")["answer"]

    class _R:
        def json(self):
            return lines
    monkeypatch.setattr("modules.integrations.loki.LokiIntegration._get",
                        lambda self, path, **p: {"ok": True, "response": _R()})
    walked = os.environ.get("NMAS_BOARD_LOGS_DOC", "")
    if walked:
        # A walk: the logs reader's stored document as the host holds it (names and counts),
        # drawn as of now for the network's devices it names.
        from modules import reader_job
        with open(walked, encoding="utf-8") as fh:
            doc = json.load(fh)
        os.makedirs(os.path.dirname(reader_job.store_path("logs-summary")), exist_ok=True)
        with open(reader_job.store_path("logs-summary"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        patch_clock(monkeypatch, "modules.logs_page", now=lambda: doc["last_good"]["value"]
                            ["read_at_ts"])
        import app as A
        with browser.Served(A.app) as served:
            _shoot("logs-walk", "", lambda w: "/v2/history/query/syslog?list=Lab&range=30d", served,
                   widths=((1440, 1.0),))
        return
    T._store(T._read(previous=T._read()))
    import app as A
    with browser.Served(A.app) as served:
        _shoot("logs", "AskLogs.dc.html",
               lambda w: "/v2/history/query/syslog?list=Lab&range=120d&sev=all&d=r4", served,
               widths=((1440, 1.0), (390, 2.0)))


def test_logs_tail(tmp_path, monkeypatch):
    """C675's board D (LogsTail, 1440) beside the sidebar's Logs, the live tail, fed by the
    logs-tail reader's value built from real lines of the lab's Loki (tests/test_logs_tail's
    fixtures); and the same page arrived from History › Query, filtered, and paused; or, as a
    walk, the reader's stored document as the host holds it (`NMAS_BOARD_TAIL_DOC`)."""
    from tests import browser
    from tests import test_logs_tail as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import reader_job
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: reader_job.read_cached(name))
    # The reader keeps each device's buffer beside its store (C3166): both in this test's own.
    monkeypatch.setattr("modules.reader_job.store_path",
                        lambda name: str(tmp_path / "readers" / f"{name}.json"))
    path = reader_job.store_path("logs-tail")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    walked = os.environ.get("NMAS_BOARD_TAIL_DOC", "")
    if walked:
        with open(walked, encoding="utf-8") as fh:
            doc = json.load(fh)
    else:
        doc = {"last_attempt": {"at": "2026-10-11T18:20:17Z", "ok": True, "error": ""},
               "last_good": {"value": T._read(), "value_at": "2026-10-11T18:20:12Z"}}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)
    paused = doc["last_good"]["value"]["lines"][5]["at"] if \
        len(doc["last_good"]["value"].get("lines") or []) > 5 else ""
    import app as A
    with browser.Served(A.app) as served:
        _shoot("logs-tail" + ("-walk" if walked else ""), "" if walked else "LogsTail.dc.html",
               lambda w: "/v2/logs?list=Lab", served, widths=((1440, 1.0), (390, 2.0)))
        if not walked:
            _shoot("logs-tail-came", "", lambda w: "/v2/logs?list=Lab&d=s3&sev=error&from=query",
                   served, widths=((1440, 1.0),))
            _shoot("logs-tail-paused", "", lambda w: f"/v2/logs?list=Lab&paused={paused}",
                   served, widths=((1440, 1.0),))


def test_history_query(tmp_path, monkeypatch):
    """C667's board A (AskLibrary, 1440) beside History › Query, the logs reader's value built
    from the same real captures as the logs shot."""
    from types import SimpleNamespace

    from tests import browser
    from tests import test_logs_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), T.MANAGED)])
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    T._store(T._read(previous=T._read()))
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-query", "AskLibrary.dc.html", lambda w: "/v2/history?tab=query", served,
               widths=((1440, 1.0), (390, 2.0)))
        # C720: Ask your own at a desk, at half a screen and at phone width, a LogQL query in it.
        ask = ("/v2/history/query/metric/ask?list=Lab&lang=logql&range=30d&q="
               "%7Bjob%3D~%22.%2B%22%7D+%7C%3D+%22%25SYS-5-CONFIG_I%22")
        _shoot("history-ask", "", lambda w: ask, served,
               widths=((1440, 1.0), (960, 1.0), (390, 2.0)))


def test_history_ask_logs(tmp_path, monkeypatch):
    """Board F3 (QueryBuilderLogs3, 1440, and QueryBuilderLogs3Phone, 390; approved 2026-10-15)
    beside Ask your own's logs builder, Loki answering with the real captures of 2026-10-15
    (tests/test_history_ask_logs.py's stand-in): the board's counts question (OSPF adjacency
    changes for r1 and s1, counted every hour, the capture's step), its Lines view (the last
    hour's lines), and the three states the answer can be in."""
    from types import SimpleNamespace

    from tests import browser
    from tests import test_history_ask_logs as F
    from tests import test_logs_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), T.MANAGED)])
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    T._store(T._read(previous=T._read()))
    monkeypatch.setattr("modules.history_logq._now", lambda: F.NOW)
    monkeypatch.setattr("modules.history_logq.roles", lambda ln: [("router", 5), ("switch", 4)])
    loki = F.FakeLoki()
    monkeypatch.setattr("modules.history_logq._client", lambda list_name, wait=65.0: loki)
    from modules import history_logq
    # The loki-labels reader read before the page is served, as the host's background reads
    # it (C4038: the answer is "Couldn't load" until it has, C3166).
    F.fill_labels()
    base = "/v2/history/query/ask/logs?list=Lab"
    counts = (base + "&dev=r1&dev=s1&sev=5&mn=%25OSPF-5-ADJCHG&has=Neighbor&show=counts"
              "&every=1h&ask=1&hl=count")
    settled = "!document.querySelector('.panel-wait')"
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-ask-logs", "QueryBuilderLogs3.dc.html", lambda w: counts, served,
               settled=settled, widths=((1440, 1.0), (1280, 1.0)))
        _shoot("history-ask-logs", "QueryBuilderLogs3Phone.dc.html", lambda w: counts, served,
               settled=settled, widths=((390, 2.0),))
        _shoot("history-ask-logs-lines", "", lambda w: base + "&range=1h&ask=1", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("history-ask-logs-refused", "", lambda w: base + "&range=custom&from=2026-08-31"
               "%2008:25&to=2026-10-15%2008:25&ask=1", served, widths=((1440, 1.0),))
        # The operator's walk of 2026-10-26: a kind and a device the range does not hold, kept
        # and marked; a mnemonic chosen while the text names another, warned with its drop.
        _shoot("history-ask-logs-leftovers", "", lambda w: base + "&job=no-such-kind&dev=r99"
               "&mn=%25LINK-3-UPDOWN&has=OSPF-5-ADJCHG", served, widths=((1440, 1.0),
                                                                         (390, 2.0)))
        loki.empty = True
        _shoot("history-ask-logs-empty", "", lambda w: base + "&range=1h&has=Neighbor&ask=1",
               served, widths=((1440, 1.0),))
        loki.empty, loki.fail = False, "Timed out after 65.0s"
        _shoot("history-ask-logs-down", "", lambda w: base + "&ask=1", served,
               widths=((1440, 1.0),))
        # Reveal… (C818): the capture with its one planted secret-bearing line
        # (tests/test_log_reveal.py), the box opened with a reason, then the line revealed.
        from tests.browser import Browser
        from tests.test_log_reveal import REASON, plant
        loki.fail = ""
        monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path / "lab"))
        plant(loki)
        for width, scale in ((1440, 1.0), (390, 2.0)):
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect", {"width": width,
                                                                      "height": 1000})
                b.go(served.url(base + "&range=1h&ask=1"))
                if width < 480:
                    b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                         f"document.body.style.maxWidth = '{width}px'; return 1")
                b.wait_for("return document.querySelector('.lq-rvbox summary')", 15)
                b.js("var s = document.querySelector('.lq-rvbox summary'); s.click();"
                     "s.scrollIntoView({block: 'center'});"
                     "document.querySelector('.lq-rvbox input[name=reason]').value = "
                     f"{json.dumps(REASON)}; return 1")
                _full(b, os.path.join(OUT, f"history-ask-logs-reveal-ask-page-{width}.png"))
                b.js("document.querySelector('.lq-rvbox button[type=submit]').click(); return 1")
                b.wait_for("return document.querySelector('.lq-rv-line')", 15)
                _full(b, os.path.join(OUT, f"history-ask-logs-revealed-page-{width}.png"))
    history_logq.forget()


def test_history_ask_metrics(tmp_path, monkeypatch):
    """Board E3 (QueryBuilderMetrics3, 1440, and QueryBuilderMetrics3Phone, 390; approved
    2026-10-15) beside Ask your own's metrics builder, Prometheus answering with the real
    captures of 2026-10-15 (tests/test_history_ask_metrics.py's stand-in), Loki's bounds from
    F3's, Grafana's data sources from their capture (the long-term store's row): the board's
    question (bytes in per role over three days) asked, with the filter editor, From… to… and
    the operation menu open as the board draws them; the phone; and the three states."""
    import copy
    from types import SimpleNamespace

    from tests import browser
    from tests import test_history_ask_logs as F
    from tests import test_history_ask_metrics as E
    from tests import test_logs_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), T.MANAGED)])
    monkeypatch.setattr("modules.history_promq._now", lambda: E.NOW)
    prom = E.FakeProm()
    monkeypatch.setattr("modules.history_promq._client", lambda list_name, wait=125.0: prom)
    loki = F.FakeLoki()
    monkeypatch.setattr("modules.history_logq._client", lambda list_name, wait=65.0: loki)
    with open(os.path.join(os.path.dirname(__file__), "fixtures", "grafana", "dashboards",
                           "datasources_api.json"), encoding="utf-8") as fh:
        datasources = json.load(fh)
    monkeypatch.setattr("modules.device_page._cached", lambda name, list_name=None: (
        {"datasources": datasources}, "2026-10-15T09:00:00Z", ""))
    from modules import list_settings
    real = list_settings.value
    history = next(d["uid"] for d in datasources if d["name"].startswith("Thanos"))
    monkeypatch.setattr("modules.list_settings.value", lambda ln, key, default=None: (
        history if key == "grafana_history_datasource_uid" else real(ln, key, default)))
    from modules import history_logq, history_promq, saved_views
    history_promq.forget()
    history_logq.forget()
    spec = history_promq.ask(E.BOARD)[0]
    saved_views.save("Lab", "Bytes in per role, bits",
                     history_promq.PAGE_PATH + history_promq.qs(spec, over={"ask": "1"}),
                     "operator@example.com")
    saved_views.save("Lab", "Who stopped answering", "/v2/history/query/metric/ask?lang=promql"
                     "&q=up+%3D%3D+0&range=24h", "operator@example.com")
    saved_views.save("Lab", "OSPF adjacency changes, by device", "/v2/history/query/ask/logs"
                     "?mn=%25OSPF-5-ADJCHG&show=counts&ask=1", "operator@example.com")
    base = history_promq.PAGE_PATH
    board = base + history_promq.qs(spec, "Lab", {"ask": "1", "hl": "op3", "fe": "1", "mq": "octets",
                                                  "fl": "ifDescr", "fo": "!~",
                                                  "fv": "Loopback.*"})
    asked = base + history_promq.qs(spec, "Lab", {"ask": "1", "hl": "op3", "mq": "octets"})
    # The builder is drawn into its page's starting slot once the page has drawn (C3166).
    slot = "!document.querySelector('#lq[aria-busy]')"
    opened = (slot + " && !document.querySelector('.panel-wait') && "
              "(document.querySelector('.lq-pickbox').open = true, "
              "document.querySelector('[data-keep=pq-op-add]').open = true, true)")
    settled = slot + " && !document.querySelector('.panel-wait')"
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-ask-metrics", "QueryBuilderMetrics3.dc.html", lambda w: board, served,
               settled=opened, widths=((1440, 1.0), (1280, 1.0)))
        _shoot("history-ask-metrics", "QueryBuilderMetrics3Phone.dc.html", lambda w: asked,
               served, settled=settled, widths=((390, 2.0),))
        # The operator's walk of 2026-10-26: a device chosen that the range does not hold,
        # kept and marked.
        _shoot("history-ask-metrics-unseen", "", lambda w: base + history_promq.qs(
            dict(spec, dev=["r99"]), "Lab", {}), served, widths=((1440, 1.0),), settled=slot)
        refused = copy.deepcopy(prom.config)
        prom.config["data"]["yaml"] = prom.config["data"]["yaml"].replace(
            "scrape_interval: 30s", "scrape_interval: 1m")
        history_promq.forget()
        bad = dict(spec, op=["rate:1m", "bits", "sum:role"])
        _shoot("history-ask-metrics-refused", "", lambda w: base + history_promq.qs(
            bad, "Lab", {"ask": "1"}), served, widths=((1440, 1.0),), settled=settled)
        prom.config = refused
        history_promq.forget()
        prom.empty = True
        june = dict(spec, **{"from": "2026-06-01 06:00", "to": "2026-07-01 06:00"})
        _shoot("history-ask-metrics-empty", "", lambda w: base + history_promq.qs(
            june, "Lab", {"ask": "1"}), served, widths=((1440, 1.0),), settled=settled)
        prom.empty, prom.fail = False, "Could not connect to http://192.0.2.10:9090"
        _shoot("history-ask-metrics-down", "", lambda w: asked, served, widths=((1440, 1.0),),
               settled=slot)
    history_promq.forget()
    history_logq.forget()


def _words_step(world, answer, words):
    """Ask in words' step: *answer* planted for the adapter, *words* typed, Fill pressed."""
    def step(b):
        world.answer = answer
        b.js("var i = document.getElementById('lq-words'); i.value = " + json.dumps(words)
             + "; document.querySelector('[data-op=ask-in-words]').click(); return 1")
    return step


_W_NOTE = "(document.querySelector('.lq-words + .notice') || {}).textContent || ''"


def test_history_ask_words(tmp_path, monkeypatch):
    """8.1's board (`AskWords.dc.html`, 1440; drawn under the Phase 7 mode after the row was
    built) beside the metrics builder's Ask in words row, on tests/test_ai_nl_query.py's site
    (the builder's stand-in Prometheus, hosted AI allowed, the adapter answering as planted):
    the row; filled; a question back; Mercury's own answer; refused; then hosted AI off."""
    from tests import ai_controls_check as AIC
    from tests import browser
    from tests import test_ai_nl_query as Q
    from tests import test_history_ask_metrics as HM

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    webs = HM.web.__wrapped__(tmp_path, monkeypatch)
    worlds = Q.world.__wrapped__(tmp_path, monkeypatch)
    site = Q.site.__wrapped__(next(webs), next(worlds), monkeypatch)
    w = site.world
    url = "/v2/history/query/ask/metrics?list=Lab"
    states = [
        ("row", None, "!!document.getElementById('lq-words')"),
        ("filled", _words_step(w, Q._choices(), "input errors per interface, the top 5"),
         f"/Filled from your words/.test({_W_NOTE})"),
        ("ask", _words_step(w, Q._choices(outcome="ask", metric="",
                                          question="Which device, or one line per device?"),
                            "average cpu usage over the past 7 days"),
         f"/One question first/.test({_W_NOTE})"),
        ("guide", _words_step(w, None, "how is the weather on r1"),
         f"/answered this itself/.test({_W_NOTE})"),
        ("refused", _words_step(w, Q._choices(metric="ifInErrorz"),
                                "input errors per interface, the top 5"),
         f"/Not filled/.test({_W_NOTE})")]
    import app as A
    try:
        with browser.Served(A.app) as served:
            _d_walk("history-ask-words", served, url, states,
                    boards=(("AskWords.dc.html", 1440),),
                    widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
            AIC.set_state(monkeypatch, "ai_off")
            _d_walk("history-ask-words-off", served, url, [
                ("off", None, "!!document.querySelector('[data-ai-off-reason=ask_in_words]')")],
                widths=((1440, 1.0), (390, 2.0)))
    finally:
        next(worlds, None)
        next(webs, None)


def test_history_ask_words_logs(tmp_path, monkeypatch):
    """8.1's board's last state beside the logs builder's Ask in words row, on
    tests/test_ai_nl_logs.py's world (the builder's stand-in Loki): the row, then filled."""
    from tests import browser
    from tests import test_ai_nl_logs as L
    from tests import test_history_ask_logs as HL

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    webs = HL.web.__wrapped__(tmp_path, monkeypatch)
    w = L.world.__wrapped__(next(webs), monkeypatch, tmp_path)
    import app as A
    try:
        with browser.Served(A.app) as served:
            _d_walk("history-ask-words-logs", served, "/v2/history/query/ask/logs?list=Lab", [
                ("row", None, "!!document.getElementById('lq-words')"),
                ("filled", _words_step(w, L._choices(range="7d"),
                                       "OSPF adjacency changes per device, last 7 days"),
                 f"/Filled from your words/.test({_W_NOTE})"),
                # The operator's walk of 2026-10-26: not filled, the builder is marked left
                # from the previous question and Ask is off until kept.
                ("left", _words_step(w, L._choices(outcome="refuse", mnemonics=[],
                                                   why_not="logs do not hold CPU"),
                                     "the CPU from the logs"),
                 "!!document.getElementById('lq-left')")],
                widths=((1440, 1.0), (390, 2.0)))
    finally:
        next(webs, None)


def test_history_metric(tmp_path, monkeypatch):
    """C667's board B (AskMetric, 1440) beside the metrics question, Grafana answering with a
    real capture (tests/fixtures/grafana/dsquery/throughput.json)."""
    from tests import browser
    from tests import test_history_query as Q

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import device_page
    g = Q._Grafana()
    monkeypatch.setattr(device_page, "_cached", lambda name, list_name=None: (
        {"datasources": [{"uid": "prom", "type": "prometheus", "name": "Prometheus",
                          "isDefault": True}]}, "2026-10-11T09:00:00Z", ""))
    monkeypatch.setattr(device_page, "grafana_client", lambda list_name: g)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("history-metric", "AskMetric.dc.html",
               lambda w: "/v2/history/query/metric/errors?range=30d", served,
               settled="!document.querySelector('.panel-wait')",
               widths=((1440, 1.0), (390, 2.0)))
        # Board A's CPU and memory question in board B's layout: per device, no interface.
        _shoot("history-metric-cpu", "", lambda w: "/v2/history/query/metric/cpu?d=r1&range=7d",
               served, settled="!document.querySelector('.panel-wait')",
               widths=((1440, 1.0), (390, 2.0)))


def test_topology(tmp_path, monkeypatch):
    """P.11's boards A (TopoDesktop, 1440) and B (TopoPhone, 390) beside the page, the reader's
    value built from the real captures (the lab as on the host: r5 retired, outside)."""
    from tests import browser
    from tests.test_topology_v2 import _store, _value

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    walked = os.environ.get("NMAS_BOARD_TOPOLOGY_DOC", "")
    if walked:
        # A walk: the reader's stored document as the host holds it (addresses taken out
        # before it left the host), drawn for the network it names.
        from modules import reader_job
        with open(walked, encoding="utf-8") as fh:
            doc = json.load(fh)
        name = next(iter(doc["last_good"]["value"]["networks"]))
        os.makedirs(os.path.dirname(reader_job.store_path("topology-graph")), exist_ok=True)
        with open(reader_job.store_path("topology-graph"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        monkeypatch.setattr("modules.nsot.listref.exists", lambda n: n == name)
        import app as A
        with browser.Served(A.app) as served:
            _shoot("topology-walk", "", lambda w: f"/v2/topology?list={name}", served,
                   widths=((1440, 1.0), (390, 2.0)))
        return
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    _store(_value())
    import app as A
    with browser.Served(A.app) as served:
        _shoot("topology-desktop", "TopoDesktop.dc.html", lambda w: "/v2/topology?list=Lab",
               served, widths=((1440, 1.0), (1280, 1.0)))
        _shoot("topology-phone", "TopoPhone.dc.html", lambda w: "/v2/topology?list=Lab",
               served, widths=((390, 2.0),))
        # The board's selected states: a link picked from the attention list (its card on the
        # desktop, its sheet on the phone), and the phone's Map tab.
        sel = "sel=r1%3AGi3~s1%3AGi0%2F2"
        _shoot("topology-desktop-sel", "", lambda w: f"/v2/topology?list=Lab&{sel}", served,
               widths=((1440, 1.0),))
        _shoot("topology-phone-sel", "", lambda w: f"/v2/topology?list=Lab&{sel}", served,
               widths=((390, 2.0),))
        _shoot("topology-phone-map", "", lambda w: "/v2/topology?list=Lab&tab=map", served,
               widths=((390, 2.0),))
        # Board D (C693, C694): r1 to r5's peering with r3, traced over the captured answers.
        from modules import path_trace as P
        from tests.test_path_trace import _reader
        net = _value()["networks"]["Lab"]
        got = P.trace("r1", "198.51.100.1", P.owners(net["nodes"], net["layers"]["bgp"]),
                      _reader("198.51.100.1"),
                      {n for n, v in net["nodes"].items() if v.get("managed")})
        P._write("Lab", {"id": "d" * 32, "state": "done", "source": "r1",
                         "dest": "198.51.100.1", "actor": "test-person@example.invalid",
                         "dest_words": "r5 (outside, AS 65002): 198.51.100.1, r3's peering",
                         "reading": [], "read": ["r1", "r3", "r4"], "runs": ["r-1", "r-2"],
                         "branches": got["branches"], "delivered": got["delivered"],
                         "started_at": time.time() - 20, "finished_at": time.time() - 15})
        path = f"a=r1&b=198.51.100.1&trace={'d' * 32}"
        _shoot("topology-path", "TopoPathTrace.dc.html",
               lambda w: f"/v2/topology?list=Lab&{path}", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        # Board E (C691): Snap to grid on.
        _shoot("topology-snap", "TopoSnap.dc.html", lambda w: "/v2/topology?list=Lab&snap=1",
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))


def test_topology_additions(tmp_path, monkeypatch):
    """C3033: Topology's four regions built after boards D and F, beside
    docs/boards/topology-additions.html (copied into NMAS_BOARDS_DIR; artboards H to L on one
    page) at 1440, 1280 and 390. On tests/test_sdn_trace_v2.py's fabric, Path… on the flow
    tables with From a choice (H), then a host chosen, an address no controller lists
    (192.0.2.99, ICMP echo) typed in to and Trace the path pressed (I), then a host chosen in
    via on the answer's form and Trace the path pressed again (I, C3031); on tests/test_sdn_topology.py's kit with Prometheus not
    answering, the routed map not drawn (J) and the "Not scraped (N)" group pressed open (K)."""
    from tests import browser
    from tests import test_sdn_topology as ST
    from tests import test_sdn_trace_v2 as V
    from tests.test_topology_v2 import _store

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = V.web.__wrapped__(tmp_path, monkeypatch)
    next(gen)
    try:
        import app as A
        form = "document.querySelector('form.topo-popform')"
        traced = (f"var f = {form}; var s = f.querySelector('select[name=src]'); "
                  "s.value = '00:00:00:00:00:01'; s.dispatchEvent(new Event('change')); "
                  "f.querySelector('input[name=dst]').value = '192.0.2.99'; "
                  "f.querySelector('button[type=submit]').click()")
        # C3031: the same address sent through a next hop, h3 chosen in via on
        # the answer card's own form.
        card = "document.querySelector('form#topo-of-form-c')"
        via = (f"var f = {card}; var h = f.querySelector('select[name=hop]'); "
               "h.value = '00:00:00:00:00:03'; h.dispatchEvent(new Event('change')); "
               "f.querySelector('button[type=submit]').click()")
        with browser.Served(A.app) as served:
            _d_walk("topology-additions", served, "/v2/topology?list=Lab&layer=of", [
                ("from", None, f"!!{form} && !!{form}.querySelector('select[name=src]')"),
                ("address", traced, "!!document.querySelector('#topo-of-assumed')"),
                ("via", via, "!!document.querySelector('#topo-of-assumed') && /through a next "
                             "hop/.test(document.querySelector('#topo-of-assumed').textContent)")],
                boards=(("topology-additions.html", 1440),))

        def unreachable():
            raise RuntimeError("Prometheus could not be asked for lldpRemEntry: Could not "
                               "connect")
        _store(ST._kit_value(source=unreachable))
        group = "document.querySelector('details[data-keep=\"topo-att-unscraped\"]')"
        with browser.Served(A.app) as served:
            _d_walk("topology-additions", served, "/v2/topology?list=Lab", [
                ("no-prometheus", None, "!!document.querySelector('#topo-no-prometheus')"),
                ("not-scraped", f"{group}.querySelector('summary').click()",
                 f"!!{group} && {group}.open")])
    finally:
        next(gen, None)


def test_stepper(lab, monkeypatch):            # noqa: F811 (Save's lab, imported below)
    """THE stepper (2026-10-12; docs/fidelity/stepper.md) beside its boards: Save's running
    card, the one component, at the desk's 1440 beside `SaveProgress.dc.html` (C605) and at
    phone width beside `StepperPhone.dc.html`. Its rows are marked as Save's job keeps them
    (`save_op._mark`) and built by the real code (`save_page.job_card`); only the page's plan
    model is stood in for by that running card, as the page draws whichever card it is given."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import save_page
    from modules.nsot import save_op

    job, t = "c" * 32, time.time() - 30
    for host, state, trail in (
            ("r1", "through", [["save", t], ["read_back", t + 4], ["read_running", t + 10],
                               ["commit_wait", t + 22]]),
            ("r2", "through", [["save", t], ["read_back", t + 3], ["read_running", t + 9],
                               ["commit_wait", t + 21]]),
            ("s1", "running", [["save", t], ["read_back", t + 9]]),
            ("r3", "running", [["save", t], ["read_back", t + 4], ["read_running", t + 10]]),
            ("r6", "waiting", []),
            ("s9", "not_persisted", [["save", t], ["read_back", t + 5]])):
        save_op._mark(job, host, state, trail=trail)
    card = save_page.job_card("Lab", job, {"state": "running", "elapsed_s": 41,
                                           "started_at": time.time() - 41})
    monkeypatch.setattr(save_page, "plan_card", lambda *a, **k: card)
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: True)
    import app as A
    with browser.Served(A.app) as served:
        _shoot("stepper-save", "SaveProgress.dc.html", lambda w: "/v2/devices/save?list=Lab",
               served, widths=((1440, 1.0), (1280, 1.0)))
        _shoot("stepper-phone", "StepperPhone.dc.html", lambda w: "/v2/devices/save?list=Lab",
               served, widths=((390, 2.0),))


from tests.test_save_v2 import lab  # noqa: E402,F401 (test_stepper's lab: Save's own)


def test_decline(tmp_path, monkeypatch):
    """C718 (board C603's C718 page, `CoverageDecline.dc.html`, approved 2026-10-13) beside
    Coverage as built: r2's real intent (tests/test_decline's lab), a section declined through
    the real apply (board C's row), r2's IP SLA as a row not in intent (board A: the row the IP
    SLA page's suggestion fills; planted, the lab having no IP SLA policy), then the Decline…
    card opened as its button opens it, its reason typed (board B). 1440 and phone width."""
    from tests import browser
    from tests import test_decline as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import monitoring_coverage as MC
    from modules.nsot import decline, listref
    import routes.v2 as V

    lab_ = T.make_lab(tmp_path, monkeypatch)
    ref = listref.resolve(T.LIST)
    # Mgmt sources: a section r2's golden does not configure, so its decline draws (board C).
    e = decline.entry(T.LIST, T.HOST, "management", reason=T.WHY, actor="operator@example.com")
    assert decline.apply(T.LIST, T.HOST, "management", e["hash"], actor="operator@example.com",
                         reason=T.WHY, at=e["at"])["outcome"] == "declined"

    def coverage():
        c = MC.fleet(ref, devices=[(ref, dict(lab_["device"]))],
                     report=(None, "", "no reporting reader in this shot"))
        c["not_covered"] = [{"host": T.HOST, "section": "ip_sla", "suggested": True, "why": (
            "The profile's policy (upstream) suggests a probe of r2's static route's next "
            "hop, 192.0.2.1")}]
        return c

    monkeypatch.setattr(V, "_coverage", coverage)
    import app as A
    reason = T.WHY.replace(" ", "+").replace(";", "%3B").replace("'", "%27")
    card = f"/v2/monitoring/decline?list={T.LIST}&device={T.HOST}&section=ip_sla&reason={reason}"
    with browser.Served(A.app) as served, _Boards() as boards:
        for width, scale in ((1440, 1.0), (390, 2.0)):
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with browser.Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                b.go(boards.url("CoverageDecline.dc.html"))
                _full(b, os.path.join(OUT, f"decline-board-{width}.png"))
                b.go(served.url("/v2/monitoring/coverage"))
                if width < 480:
                    b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                         f"document.body.style.maxWidth = '{width}px'; return 1")
                _full(b, os.path.join(OUT, f"decline-page-{width}.png"))
                b.js("htmx.ajax('GET', arguments[0], {target: '#decline-card', "
                     "swap: 'outerHTML'}); return 1", served.url(card))
                b.wait_for("return !!document.querySelector('#decline-card .op-confirm')")
                _full(b, os.path.join(OUT, f"decline-card-page-{width}.png"))


# The screens built before the fidelity step (C650's UNCHECKED) that the operator walked in W1
# (2026-10-16), compared in groups. A board on the first canvas ("NMAS redesign mockups", the
# 2026-09-29/30 sign-offs) is read from the boards folder's `redesign/` (its Main, Logs and
# MonitoringQuery share names with the second canvas's).

# --- C650 group A: devices ---

def _group_a_boards(name, board_file, widths):
    """A board alone at each width (the page is shot by `_group_a_page`)."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as boards:
        for width, scale in widths:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                b.go(boards.url(board_file))
                _full(b, os.path.join(OUT, f"{name}-board-{width}.png"))


def _group_a_page(name, served, path, widths, act=None):
    """The page at each width, *act(b)* run on it first (a click, an htmx swap), as `_shoot`
    holds a phone's page to its column."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    settled = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"
    for width, scale in widths:
        prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
        with Browser(prefs=prefs) as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": width, "height": 1000})
            b.go(served.url(path))
            b.wait_for("return !!window.Alpine && " + settled, 15)
            if width < 480:
                b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                     f"document.body.style.maxWidth = '{width}px'; return 1")
            if act:
                act(b)
                b.wait_for("return " + settled, 15)
            _full(b, os.path.join(OUT, f"{name}-page-{width}.png"))
            if width < 480:
                png = b._call("GET", f"/session/{b.session}/screenshot")
                with open(os.path.join(OUT, f"{name}-page-{width}-first.png"), "wb") as fh:
                    fh.write(base64.b64decode(png))


def test_devices(lab, monkeypatch):            # noqa: F811 (Save's lab, imported above)
    """Devices (NSOT_GUI_BRIEF 13; the selection bar, Actions and Startup column from 7.4's
    board A, C593) beside `FleetSelect.dc.html` (1440) and the first canvas's
    `redesign/Devices.dc.html` (1440) and `redesign/DevicesPhone.dc.html` (390), on Save's lab
    (tests/test_save_v2.py: r2's real capture as its golden, r3 answering and not in the
    manifest, r4 not answering, s9 with no driver; the hourly startup check read r2 not saved
    and r3 saved). The page as it opens, and with r2 and r3 ticked and Actions open."""
    from tests import browser
    from tests.test_save_v2 import _startup_check

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot import listref

    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    _startup_check(lab, [{"list": "Lab", "device": "r2", "state": "not_persisted",
                          "detail": "the startup config does not carry username nmas"},
                         {"list": "Lab", "device": "r3", "state": "persisted"}])
    widths = ((1440, 1.0), (1280, 1.0), (390, 2.0))
    _group_a_boards("devices-fleetselect", "FleetSelect.dc.html", ((1440, 1.0), (1280, 1.0)))
    _group_a_boards("devices-redesign", "redesign/Devices.dc.html", ((1440, 1.0),))
    _group_a_boards("devices-phone", "redesign/DevicesPhone.dc.html", ((390, 2.0),))

    def tick_and_open(b):
        for host in ("r2", "r3"):
            b.click(f"#dev-{host}")
        b.wait_for("return document.querySelector('#dev-bar strong').textContent "
                   "=== '2 selected'", 5)
        b.click('#dev-bar button[aria-haspopup="menu"]')
        b.wait_for("var m=document.querySelector('#dev-bar [role=menu]'); "
                   "return m && m.offsetParent", 5)

    import app as A
    with browser.Served(A.app) as served:
        _group_a_page("devices", served, "/v2/devices", widths)
        _group_a_page("devices-selected", served, "/v2/devices", widths, act=tick_and_open)


def test_devices_at_scale(lab, monkeypatch):            # noqa: F811 (Save's lab, imported above)
    """C450: Devices past 50 rows beside board devices-at-scale A (docs/boards/
    devices-at-scale.html) at 1280 and 390, on Save's lab holding test_scale's 900-device fleet
    (tests/fixtures/fleet_scale.py), the reachability reader having read three not answering
    and the rest answering: the bar's "Select the 900 shown", the not-answering group open, the
    rest closed."""
    from tests import browser
    from tests.fixtures.fleet_scale import build_fleet
    from tests.test_save_v2 import _store

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot import listref

    rows = build_fleet(900)
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(r) for r in rows])
    _store("reachability", {"devices": {
        r["ip"]: {"hostname": r["hostname"], "list": "Lab", "answering": n >= 3}
        for n, r in enumerate(rows)}})
    import app as A
    _r = lab["client"].get("/v2/devices").get_data(as_text=True)
    assert '<details class="dev-group" data-group="down" open>' in _r, \
        "the shot's data draws the not-answering group open, or the shot shows another state"
    from tests import coverage_held
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [dict(r) for r in rows])
    coverage_held.read(monkeypatch, "Lab")
    with browser.Served(A.app) as served:
        _shoot("devices-at-scale", "devices-at-scale.html", lambda w: "/v2/devices", served,
               widths=((1280, 1.0), (390, 2.0)), settled="document.querySelector('.dev-group')")
        _shoot("coverage-at-scale", "", lambda w: "/v2/monitoring/coverage", served,
               widths=((1280, 1.0), (390, 2.0)), settled="document.querySelector('.cov-group')")


def _planned_reload(monkeypatch, host, unreachable, list_name):
    """Board PS's world: *host* held by a Reload at its wait (the reload's own steps noted on
    a real hold) inside its window, which predicts *unreachable*. Returns the hold's context
    manager, entered by the caller around its shots."""
    from modules import restarts as R
    from modules.nsot import device_ops as D

    start = time.time() - 6 * 60
    window = {"devices": [host], "list": list_name, "from": R._iso(start),
              "until": R._iso(start + 13 * 60), "by": "person@example.invalid",
              "why": "planned reload", "via": "reload", "recorded_at": R._iso(start),
              "expected": {"unreachable": list(unreachable)}}
    monkeypatch.setattr(R, "planned_rows", lambda: [window])
    monkeypatch.setattr(R, "ends", lambda: {})
    return D.hold(list_name, host, "reload", "person@example.invalid")


def test_planned_state(lab, monkeypatch):            # noqa: F811 (Save's lab, imported above)
    """Board PS (`PlannedState.dc.html`, 1440; C2274) beside Devices, the device page's header
    and its phone width, on Save's lab: r3 held by a Reload at its wait (step 4 of 6), its
    window predicting r4 (not answering) out of reach."""
    from tests import browser
    from modules.nsot import device_ops as D
    from modules.nsot import listref

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    _group_a_boards("planned-board", "PlannedState.dc.html", ((1440, 1.0),))
    import app as A
    with _planned_reload(monkeypatch, "r3", ["r4"], "Lab"), browser.Served(A.app) as served:
        for step in ("read", "window", "reload"):
            D.note(step)
        _group_a_page("planned-devices", served, "/v2/devices", _DEVICE_WIDTHS)
        _group_a_page("planned-device-r3", served, "/v2/device/r3", _DEVICE_WIDTHS)
        _group_a_page("planned-device-r4", served, "/v2/device/r4", ((1440, 1.0), (390, 2.0)))
        # Part 2, region 2: the Reload's running card, reopened on r3's page, with its
        # Expected effects read from this lab's sources (those not stored here are named).
        import threading
        from modules.nsot import capture_job
        done = threading.Event()
        job = capture_job.start("Lab", "Reload r3", "person@example.invalid",
                                lambda _j: done.wait(120) and {}, kind="reload",
                                device="r3", card="reload")
        try:
            _group_a_page("planned-reload-card", served, "/v2/device/r3",
                          ((1440, 1.0), (390, 2.0)))
        finally:
            done.set()
            capture_job.wait(job, 10)


def test_planned_state_topology(tmp_path, monkeypatch):
    """Board PS's Topology: the captures' map (test_topology's world) with r2 held by a Reload
    at its wait; its window predicts s1, which answers, so s1 is drawn as answering."""
    from tests import browser
    from tests.test_topology_v2 import _store, _value
    from modules.nsot import device_ops as D

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    _store(_value())
    import app as A
    with _planned_reload(monkeypatch, "r2", ["s1"], "Lab"), browser.Served(A.app) as served:
        for step in ("read", "window", "reload"):
            D.note(step)
        _group_a_page("planned-topology", served, "/v2/topology?list=Lab",
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))


# --- C650 group B: device ---

#: htmx at rest: a swapped-in control binds while it settles (the device-action tests' rule).
_DEVICE_SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"
_DEVICE_CARD = "document.getElementById('device-op')"
_DEVICE_WIDTHS = ((1440, 1.0), (1280, 1.0), (390, 2.0))


def _device_fx(fixture, *args):
    """A device-action test's fixture, built by calling it: imported as a fixture its `lab`
    would shadow this file's (Save's)."""
    return fixture._get_wrapped_function()(*args)


def _device_boards(shots):
    """Each (shot name, board file, width, scale): the board alone, at its own width."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as boards:
        for name, board_file, width, scale in shots:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                b.go(boards.url(board_file))
                _full(b, os.path.join(OUT, f"{name}-board-{width}.png"))


class _DevicePage:
    """One browser at one width on a device page: the page, then each action's card opened as
    its control opens it (a click on the control, or the control's own htmx request), each
    state shot whole; at phone width its first screen too."""

    def __init__(self, served, width, scale):
        self.served, self.width, self.scale = served, width, scale

    def __enter__(self):
        from tests.browser import Browser

        prefs = {"layout.css.devPixelsPerPx": str(self.scale)} if self.scale != 1.0 else {}
        self.cm = Browser(prefs=prefs)
        self.b = self.cm.__enter__()
        self.b._call("POST", f"/session/{self.b.session}/window/rect",
                     {"width": self.width, "height": 1000})
        return self

    def __exit__(self, *exc):
        from tests import browser
        try:
            self.b.go("about:blank")
            browser.close_socketio_sessions()
        finally:
            self.cm.__exit__(*exc)

    def open(self, path):
        b = self.b
        b.go(self.served.url(path))
        if self.width < 480:
            b.js(f"document.documentElement.style.maxWidth = '{self.width}px'; "
                 f"document.body.style.maxWidth = '{self.width}px'; return 1")
        b.wait_for("return !!window.Alpine && window.NMAS && "
                   "NMAS.live().state === 'connected' && " + _DEVICE_SETTLED, 20)

    def until(self, cond, timeout=30):
        self.b.wait_for(f"return ({cond}) && {_DEVICE_SETTLED}", timeout)

    def swap(self, url, until, method="GET", values=None, timeout=30):
        """The control's own request into the tab's place (`#tab-body`), as its hx-get does. An
        operation's card is drawn over the page instead (the UX fork's step 7d, `#op-layer`),
        so a marker in each place says the answer is drawn when either is replaced."""
        self.b.js("var places = [document.getElementById('tab-body'), "
                  "document.querySelector('#op-layer > .op-layer-body')];"
                  "window.nmasShotMarkers = 0;"
                  "places.forEach(function (t) { if (!t) return; var m = "
                  "document.createElement('i'); m.className = 'shot-marker'; t.appendChild(m);"
                  " window.nmasShotMarkers += 1; });"
                  "htmx.ajax(arguments[0], arguments[1], {target: '#tab-body', swap: "
                  "'innerHTML', values: arguments[2] || {}}); return 1", method, url, values)
        self.until("document.querySelectorAll('.shot-marker').length < window.nmasShotMarkers"
                   f" && ({until})", timeout)
        self.b.js("document.querySelectorAll('.shot-marker').forEach(function (m) { m.remove(); });"
                  "return 1")

    def click(self, css, until, timeout=30):
        self.b.js("var e = document.querySelector(arguments[0]); e.scrollIntoView("
                  "{block: 'center'}); e.click(); return 1", css)
        self.until(until, timeout)

    def menu(self):
        self.click('.page-actions button[aria-haspopup="menu"]',
                   "(function () { var m = document.querySelector('.page-actions [role=menu]');"
                   " return m && m.offsetParent !== null; })()", 10)

    def type(self, css, value, until, timeout=30):
        self.b.js("var i = document.querySelector(arguments[0]); i.value = arguments[1]; "
                  "i.dispatchEvent(new Event('input', {bubbles: true})); "
                  "i.dispatchEvent(new Event('change', {bubbles: true})); return 1", css, value)
        self.until(until, timeout)

    def shot(self, name):
        b = self.b
        b.js("window.scrollTo(0, 0); return 1")
        _full(b, os.path.join(OUT, f"{name}-page-{self.width}.png"))
        if self.width < 480:
            png = b._call("GET", f"/session/{b.session}/screenshot")
            with open(os.path.join(OUT, f"{name}-page-{self.width}-first.png"), "wb") as fh:
                fh.write(base64.b64decode(png))


def test_device_page(tmp_path, monkeypatch):
    """The device page's shell and Actions menu (redesign `Device`, 1440; `DevicePhone`, 390;
    the manual's board 7, `ActionsMenu`) and Capture (boards 1, 2 and 4), on test_capture's
    lab: r2's REAL configuration and committed intent, the device read replaced by r2 with
    `load-interval 30` on Gi2 (tests/test_device_capture_v2.py's lab and `_broken`). The card
    opened from the menu's row, the read run, the preview arriving by the job's announcement,
    the confirm clicked; then r2 moved before a confirm."""
    from tests import browser
    from tests import test_device_capture_v2 as T
    from tests.test_intent_match import _broken

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = _device_fx(T.lab, tmp_path, monkeypatch)
    lab["running"]["r2"] = _broken(lab["captured"])
    _device_boards([("device", "redesign/Device.dc.html", 1440, 1.0),
                    ("device", "redesign/DevicePhone.dc.html", 390, 2.0),
                    ("device-menu", "ActionsMenu.dc.html", 1440, 1.0),
                    ("device-capture", "DevCapturePreview.dc.html", 1440, 1.0),
                    ("device-capture", "DevCapturePhone.dc.html", 390, 2.0),
                    ("device-capture-result", "DevCaptureResult.dc.html", 1440, 1.0)])
    ready = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-confirm')"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.shot("device")
                p.menu()
                p.shot("device-menu")
                p.click('.page-actions a[data-op="capture"]', ready, 60)
                p.shot("device-capture")
        # The result, then r2 moving between a preview and its confirm (the board's second
        # card): the test's own move, load-interval 30 to 60.
        moved = _broken(lab["captured"]).replace("load-interval 30", "load-interval 60")
        for width, scale in ((1440, 1.0), (390, 2.0)):
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.swap("/v2/device/r2/capture?back=overview", ready, timeout=60)
                # C4037: r2 departs from its intent (`_broken`), so its result is amber,
                # "Recorded; differs from intent", never green over a departure (C1273;
                # tests/test_device_capture_v2.py's result test).
                p.click("#device-op .op-confirm",
                        f"{_DEVICE_CARD} && /op-warn/.test({_DEVICE_CARD}.className)")
                p.shot("device-capture-result")
                if width == 1440:
                    lab["running"]["r2"] = moved
                    p.swap("/v2/device/r2/capture?back=overview", ready, timeout=60)
                    lab["running"]["r2"] = moved.replace("load-interval 60", "load-interval 90")
                    p.click("#device-op .op-confirm",
                            f"{_DEVICE_CARD} && /op-warn/.test({_DEVICE_CARD}.className)")
                    p.shot("device-capture-moved")
        # Inside a planned-restart window (C1025): the reachability reader's row for r2 says
        # not answering and a window covers it, so the real `answering` draws the header's
        # "Restarting as planned" chip (its words: tests/test_planned_restart_quiet.py).
        from modules import device_page

        cached = device_page._cached
        down = {"answering": False, "last_result": "missed", "since": "2026-10-17T00:08:02Z",
                "checked_at": "2026-10-17T00:09:02Z", "list": "Default"}   # the reader's row

        class _Every(dict):
            def __bool__(self):
                return True

            def get(self, key, default=None):
                return down

        monkeypatch.setattr(device_page, "_cached", lambda reader, *a, **k: (
            ({"devices": _Every()}, "2026-10-17T00:09:02Z", "") if reader == "reachability"
            else cached(reader, *a, **k)))
        monkeypatch.setattr(device_page, "_planned", lambda host, list_name, row: {
            "level": "plan", "words": "Restarting as planned · by person@example.invalid · "
                                      "back by ~2026-10-17T00:27:00Z",
            "title": "Inside the planned-restart window", "link": host})
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.shot("device-planned")


def test_device_header(tmp_path, monkeypatch):
    """The UX fork's step 7, slices 7a to 7c (C4452): board device-header (docs/boards/
    device-header.html, copied into NMAS_BOARDS_DIR; artboards A to D) beside r2's page on
    test_capture's lab, its last 24 hours held by the reachability reader (a missed hour and a
    down one) and its adjacencies (two up, one down): the Overview's tiles, the header's
    buttons and More, Activity with its two views, and the Ask card opened from the command
    bar, at 1280 and at phone width; slice 7d's board device-op beside an operation's card
    drawn over the page; and step 8's board device-config beside Configuration's sections,
    Interfaces chosen, and a field edited with the changes tray at the foot (8c, E)."""
    from tests import browser
    from tests import test_device_capture_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _device_fx(T.lab, tmp_path, monkeypatch)
    _device_boards([("device-header", "device-header.html", 1280, 1.0),
                    ("device-header", "device-header.html", 390, 2.0),
                    ("device-op", "device-op.html", 1280, 1.0),
                    ("device-op", "device-op.html", 390, 2.0),
                    ("device-config", "device-config.html", 1280, 1.0),
                    ("device-config", "device-config.html", 390, 2.0)])
    from modules import device_page, neighbours

    now = time.time()
    iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - s))  # noqa: E731
    shape = {"o": "720", "m": "720.2.0", "d": "720.40.37"}
    row = {"answering": True, "last_result": "answered", "since": iso(5 * 3600),
           "checked_at": iso(20), "list": "Default",
           "hours": {"hour": int(now // 3600) * 3600,
                     "cells": " ".join(shape[c] for c in "o" * 14 + "dm" + "o" * 8)}}

    class _Every(dict):
        def __bool__(self):
            return True

        def get(self, key, default=None):
            return row

    cached = device_page._cached
    monkeypatch.setattr(device_page, "_cached", lambda reader, *a, **k: (
        ({"devices": _Every()}, iso(20), "") if reader == "reachability"
        else cached(reader, *a, **k)))
    held = []
    monkeypatch.setattr(neighbours, "held_view", lambda ref, dev: held.append(
        dev.get("hostname", "")) or {
        "device": dev.get("hostname", ""), "errors": [], "configured": True,
        "protocols": [{"proto": "ospf", "words": "OSPF", "rows": []},
                      {"proto": "bgp", "words": "BGP", "rows": []}],
        "counts": {"up": 2, "down": 1, "not_seen": 0, "unexpected": 0},
        "held": {"state": "held", "at": iso(60)}})
    tiles = "!!document.querySelector('[data-device-health]')"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in ((1280, 1.0), (390, 2.0)):
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.until(tiles)
                p.shot("device-header")
                # 7d (board device-op): an operation's card over the page, Declare a fault
                # drill…'s, which reads and sends nothing (Save running config's starts a
                # read, whose job this lab leaves failed in the top bar).
                p.menu()
                p.click('.page-actions .menu-item[data-op="fault-drill"]',
                        "!document.getElementById('op-layer').hidden && "
                        "!!document.querySelector('#op-layer #device-op:not([aria-busy])')")
                p.shot("device-op")
                p.click('#op-layer #device-op button[hx-target="#tab-body"]',
                        "document.getElementById('op-layer').hidden")
                p.menu()
                p.shot("device-header-more")
                p.open("/v2/device/r2?tab=logs")
                p.until("!!document.querySelector('#tab-body #logs')")
                p.shot("device-header-activity")
                # 8a (board device-config): Configuration's sections, Interfaces chosen.
                p.open("/v2/device/r2?tab=intent&sec=interfaces")
                p.until("!!document.querySelector('[data-sec-shown=\"interfaces\"]')")
                p.shot("device-config")
                # 8c (board device-config E): a field edited, the changes tray at the foot.
                p.b.type('[data-intent-field][data-path*="description"]', " x")
                p.until("!document.querySelector('[data-intent-tray]').hidden")
                p.shot("device-config-tray")
                p.click("[data-tray-discard]",
                        "document.querySelector('[data-intent-tray]').hidden")
                p.click("form.cmd-bar .cmd-bar-card",
                        "!!document.querySelector('#tab-body #ask')")
                p.shot("device-header-ask")
    # The tiles drew the adjacencies Mercury holds for r2, on each width's Overview.
    assert held and set(held) == {"r2"}, held


def test_device_deploy(tmp_path, monkeypatch):
    """Plan a deploy… (boards 5 and 6, and C506's `DeployExpected`) on the deploy tests' lab
    (tests/test_device_deploy_v2.py's `deploy`: r2's real capture, its golden lacking
    `lldp run` and carrying `load-interval 30`, its intent shutting Gi3), the device path spied
    as those tests spy it and held until the running card is shot: the card with the residue
    ticked and its reason, the dangerous line waiting on its own; then given, confirmed, the
    one stepper running, the result; and a failed verify rolled back."""
    import threading

    from tests import browser
    from tests import test_device_deploy_v2 as D
    from tests import test_profile_apply as P

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = _device_fx(D.deploy, _device_fx(P.lab, monkeypatch, tmp_path), monkeypatch)
    sent = []
    D._spy(monkeypatch, sent_hash=sent)
    import routes.deploy as rd
    gate = {"open": threading.Event()}

    def held(spy):
        def one(*a, **k):
            gate["open"].wait(60)
            return spy(*a, **k)
        return one

    monkeypatch.setattr(rd, "_deploy_one", held(rd._deploy_one))
    _r, plain = D._get(lab, "/v2/device/r2/deploy?" + D._reasons()[1:])
    rid = D._residue_id(plain)
    from urllib.parse import quote
    ticked = f"/v2/device/r2/deploy?back=overview&rm={quote(rid)}&why::{quote(rid)}=" \
             "left+over+from+the+old+design"
    _r, card = D._get(lab, ticked + D._reasons())
    sent.append(D._vals(card)["command_hash"])
    _device_boards([("device-deploy", "DevDeployPreview.dc.html", 1440, 1.0),
                    ("device-deploy-expected", "DeployExpected.dc.html", 1440, 1.0),
                    ("device-deploy-result", "DevDeployResult.dc.html", 1440, 1.0)])
    stepper = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('[data-run-stepper]')"
    confirm = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-confirm')"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.swap(ticked, f"{_DEVICE_CARD} && "
                               f"{_DEVICE_CARD}.querySelector('input[name=\"dz::0\"]')")
                p.shot("device-deploy")
                if width == 1280:
                    continue
                p.swap(ticked + D._reasons(), confirm)
                p.shot("device-deploy-ready")
                gate["open"] = threading.Event()
                p.click("#device-op .op-confirm", stepper)
                p.shot("device-deploy-running")
                gate["open"].set()
                p.until(f"{_DEVICE_CARD} && /op-ok/.test({_DEVICE_CARD}.className)", 30)
                p.shot("device-deploy-result")
        D._spy(monkeypatch, outcome="failed", rollback={
            "state": "restored",
            "detail": "the rollback undid what landed and read r2 back as it was"})
        with _DevicePage(served, 1440, 1.0) as p:
            p.open("/v2/device/r2")
            p.swap(ticked + D._reasons(), confirm)
            p.click("#device-op .op-confirm",
                    f"{_DEVICE_CARD} && /Rolled back/.test({_DEVICE_CARD}.textContent)")
            p.shot("device-deploy-rolledback")


def test_device_rotate_persist(tmp_path, monkeypatch):
    """Rotate credential… (board 3) and Persist on test_persist_screen's lab with the rotate
    tests' fakes of the device-facing calls (tests/test_device_rotate_v2.py's `rot`): the card
    while another person's deploy holds r2 (its check failing by name), the same card once the
    hold is released (redrawn by the release's announcement), the result; Persist's card and
    its result. Persist's only board is the first canvas's `PersistRunningHelp`."""
    from tests import browser
    from tests import test_device_rotate_v2 as RV
    from tests import test_persist_effect as PE
    from tests import test_persist_screen as PS

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot import device_ops
    _device_fx(RV.rot, _device_fx(PS.lab, tmp_path, monkeypatch), monkeypatch)
    pair = PE._r2({"running": PE._read("r1", "show running-config"),
                   "startup": PE._read("r1", "show startup-config")}, "r1")
    running = pair["running"].replace("\nlogging trap notifications\n",
                                      "\nlogging trap informational\n")
    _device_boards([("device-rotate-held", "DevRotateHeld.dc.html", 1440, 1.0),
                    ("device-persist", "redesign/PersistRunningHelp.dc.html", 1440, 1.0)])
    checks = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-gates')"
    ready = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-confirm')"
    ok = f"{_DEVICE_CARD} && /op-(ok|warn|danger)/.test({_DEVICE_CARD}.className)"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in ((1440, 1.0), (390, 2.0)):
            with _DevicePage(served, width, scale) as p:
                device_ops.acquire("Lab", "r2", "deploy", "alex@example.invalid")
                try:
                    p.open("/v2/device/r2")
                    p.swap("/v2/device/r2/rotate?back=overview", checks)
                    p.shot("device-rotate-held")
                finally:
                    device_ops.release("Lab", "r2")
                p.until(ready, 30)
                p.shot("device-rotate")
                p.click("#device-op .op-confirm", ok)
                p.shot("device-rotate-result")
                # C886: Persist's part reads what saving changes; r2 answers with r1's real
                # pair (tests/test_persist_effect.py), one logging line changed in running.
                monkeypatch.setattr("modules.connection.with_temp_connection",
                                    lambda dev, fn: fn(PE.Device(running, pair["startup"])))
                p.swap("/v2/device/r2/persist?back=overview",
                       ready + " && document.querySelector('#persist-effect:not([aria-busy])')")
                p.shot("device-persist")
                p.click("#device-op .op-confirm", f"{_DEVICE_CARD} && "
                        f"/Recorded/.test({_DEVICE_CARD}.textContent)")
                p.shot("device-persist-result")


def test_in_progress(tmp_path, monkeypatch):
    """C537: the top bar's In progress chip (boards A, `TopBarDesktop`, and B, `TopBarPhone`)
    and a device page reopening its card (board C, `Reattach`), on test_persist_screen's lab
    with the rotate tests' fakes (tests/test_device_rotate_v2.py's `rot`), the rotation held at
    its first step until the test lets it go: nothing running; the rotation confirmed on r2's
    page and the person gone to Devices (the chip, its list opened); r2's page opened again
    (the running card reopened); the rotation finished while the person is on Devices (the
    chip's outcome, its list opened); r2's page opened again (the result reopened)."""
    import threading

    from tests import browser
    from tests import test_device_rotate_v2 as RV
    from tests import test_persist_screen as PS

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot import capture_job
    from modules.nsot import credential_rotation as cr
    _device_fx(RV.rot, _device_fx(PS.lab, tmp_path, monkeypatch), monkeypatch)
    monkeypatch.setattr("modules.integration_groups.network_names", lambda: ["Lab"])
    gate, real = threading.Event(), cr.rotate
    monkeypatch.setattr(cr, "rotate", lambda *a, **k: (gate.wait(120), real(*a, **k))[1])
    _device_boards([("in-progress", "TopBarDesktop.dc.html", 1440, 1.0),
                    ("in-progress-phone", "TopBarPhone.dc.html", 1440, 1.0),
                    ("reattach", "Reattach.dc.html", 1440, 1.0)])
    ready = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-confirm')"
    chip = "document.querySelector('#nmas-in-progress .ip-chip')"
    opened = "document.querySelector('#nmas-in-progress details[open] .ip-menu')"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in ((1440, 1.0), (390, 2.0)):
            gate.clear()
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/devices")
                p.shot("in-progress-idle")
                p.open("/v2/device/r2")
                p.swap("/v2/device/r2/rotate?back=overview", ready)
                p.click("#device-op .op-confirm", f"{_DEVICE_CARD} && "
                        f"/Rotating/.test({_DEVICE_CARD}.textContent)")
                p.open("/v2/devices")
                p.until(chip, 15)
                p.click("#nmas-in-progress summary", opened, 10)
                p.shot("in-progress-running")
                p.open("/v2/device/r2")
                p.until("document.querySelector('.op-reopened')", 15)
                p.shot("reattach-running")
                p.open("/v2/devices")
                p.until(chip, 15)
                job = next(r["job"] for r in capture_job.card_jobs() if r["state"] == "running")
                gate.set()
                assert capture_job.wait(job, 30)
                p.until(f"{chip} && /ip-ok/.test({chip}.className)", 15)
                p.click("#nmas-in-progress summary", opened, 10)
                p.shot("in-progress-finished")
                p.open("/v2/device/r2")
                p.until("document.querySelector('.op-reopened')", 15)
                p.shot("reattach-result")


def test_device_seed(tmp_path, monkeypatch):
    """Seed intent… (board 8) on the seed tests' lab (tests/test_device_seed_v2.py's `lab`:
    r2's real golden, its intent only the bootstrap block): the card from the menu's row at
    each width, then the confirm and its result in place."""
    from tests import browser
    from tests import test_device_seed_v2 as S

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _device_fx(S.lab, tmp_path, monkeypatch)
    _device_boards([("device-seed", "DevSeed.dc.html", 1440, 1.0)])
    ready = f"{_DEVICE_CARD} && {_DEVICE_CARD}.querySelector('.op-confirm')"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.menu()
                p.shot("device-seed-menu")
                p.click('.page-actions a[data-op="seed"]', ready)
                p.shot("device-seed")
                if width == 390:
                    p.click("#device-op .op-confirm", f"{_DEVICE_CARD} && "
                            f"/Open in History/.test({_DEVICE_CARD}.textContent)")
                    p.shot("device-seed-result")


def test_device_restore(tmp_path, monkeypatch):
    """Restore from… (boards 9 and 10) on the restore tests' history (tests/
    test_device_restore_v2.py's `history`: three moments of r2, the middle one shutting Gi3),
    the device path spied and held until the running card is shot: the chooser, the middle
    moment's preview waiting on its reason, the moment before onboarding, the confirm, the
    result; and a program that moved (the test's own changed hash) refused."""
    import threading

    from tests import browser
    from tests import test_device_restore_v2 as RS
    from tests import test_profile_apply as P

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot.repo import git
    hist = _device_fx(RS.history, _device_fx(P.lab, monkeypatch, tmp_path), monkeypatch)
    RS._spy(monkeypatch)
    import routes.deploy as rd
    gate = {"open": threading.Event()}
    spy = rd._deploy_one

    def one(*a, **k):
        gate["open"].wait(60)
        return spy(*a, **k)

    monkeypatch.setattr(rd, "_deploy_one", one)
    first = git(hist["repo"], "tag", "--list", "golden/r2/*", "--sort=creatordate")[1].split()[0]
    _device_boards([("device-restore", "DevRestore.dc.html", 1440, 1.0),
                    ("device-restore-result", "DevRestoreResult.dc.html", 1440, 1.0)])
    card = _DEVICE_CARD
    preview = f"/v2/device/r2/restore/preview?back=overview&moment={hist['middle']}"
    import app as A
    with browser.Served(A.app) as served:
        for width, scale in _DEVICE_WIDTHS:
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.swap("/v2/device/r2/restore?back=overview",
                       f"{card} && {card}.querySelector('input[name=chosen]')")
                p.shot("device-restore-choose")
                p.b.js("Array.prototype.filter.call(document.querySelectorAll('#device-op "
                       "button'), function (x) { return /^Preview /.test(x.textContent.trim()); "
                       "})[0].click(); return 1")
                p.until(f"{card} && {card}.querySelector('input[name=\"dz::0\"]')")
                p.shot("device-restore")
                if width == 1280:
                    continue
                p.swap(f"/v2/device/r2/restore/preview?back=overview&moment={first}",
                       f"{card} && /onboard/i.test({card}.textContent)")
                p.shot("device-restore-before")
                p.swap(preview + RS._reason(), f"{card} && {card}.querySelector('.op-confirm')")
                gate["open"] = threading.Event()
                p.click("#device-op .op-confirm", f"{card} && {card}.querySelector("
                        "'[data-run-stepper]')")
                p.shot("device-restore-running")
                gate["open"].set()
                p.until(f"{card} && /Open in History/.test({card}.textContent)")
                p.shot("device-restore-result")
                if width == 1440:
                    p.swap(preview + RS._reason(),
                           f"{card} && {card}.querySelector('.op-confirm')")
                    p.b.js("var b = document.querySelector('#device-op .op-confirm'); var v = "
                           "JSON.parse(b.getAttribute('hx-vals')); v.command_hash = "
                           "'0000000000000000'; b.setAttribute('hx-vals', JSON.stringify(v)); "
                           "return 1")
                    p.click("#device-op .op-confirm",
                            f"{card} && /refused|Not sent/i.test({card}.textContent) && "
                            f"!{card}.querySelector('.op-confirm')")
                    p.shot("device-restore-moved")


def test_device_revert_retry(tmp_path, monkeypatch):
    """Revert intent… and Retry rolled-back change… (board 11) on the intent-ops lab with a
    rollback block recorded against change A (tests/test_device_revert_retry_v2.py's
    `blocked`): the menu offering both, the retry card waiting on its reason and then given
    one, the revert card and its result, and Retry once no block stands."""
    from tests import browser
    from tests import test_device_revert_retry_v2 as RR
    from tests import test_intent_ops as IO

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = _device_fx(IO.lab, tmp_path, monkeypatch)
    lab = _device_fx(RR.page, _device_fx(IO.classify, lab, monkeypatch), monkeypatch)
    IO._note(lab, "blocking")
    _device_boards([("device-revert", "DevRevertRetry.dc.html", 1440, 1.0)])
    card = _DEVICE_CARD
    import app as A
    with browser.Served(A.app) as served:
        # The phone first: the desk's confirm reverts the blocked commit.
        for width, scale in ((390, 2.0), (1440, 1.0)):
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r2")
                p.menu()
                p.shot("device-revert-menu")
                p.click('.page-actions a[data-op="revert-retry"][href*="op=retry"]',
                        f"{card} && {card}.querySelector('input[name=reason]')")
                p.shot("device-retry")
                p.type("#device-op input[name=reason]",
                       "the neighbour's OSPF was down for the carrier's maintenance, unrelated",
                       f"{card} && {card}.querySelector('.op-confirm')")
                p.shot("device-retry-ready")
                p.swap("/v2/device/r2/revert?back=overview",
                       f"{card} && {card}.querySelector('.op-confirm')")
                p.shot("device-revert")
                if width == 1440:
                    p.click("#device-op .op-confirm",
                            f"{card} && /What happened/.test({card}.textContent)")
                    p.shot("device-revert-result")
                    p.swap("/v2/device/r2/retry?back=overview",
                           f"{card} && !{card}.querySelector('.op-confirm')")
                    p.shot("device-retry-none")


def test_device_retire(tmp_path, monkeypatch):
    """Retire… (board 12) on the retire tests' world (tests/test_device_retire_v2.py's `page`:
    r4 and r5 in 'Lab', a real repository, CSV, manifest and credential store, NetBox holding
    r5 by hand), a target directory naming both: the card refused while no break-glass export
    holds r5's credential, the card once one does, the confirm and its result; then r5's
    address, the retired record (board 12's last card, `retired.html`)."""
    from urllib.parse import quote

    from tests import browser
    from tests import test_device_retire_v2 as RV
    from tests import test_retire as RT
    from tests import test_retire_screen as RS

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    world = _device_fx(RT.world, tmp_path, monkeypatch)
    page = _device_fx(RV.page, _device_fx(RS.screen, world, tmp_path, monkeypatch), monkeypatch)
    RV._targets(monkeypatch, tmp_path, [("r4", "192.0.2.14"), ("r5", "192.0.2.15")])
    _device_boards([("device-retire", "DevRetire.dc.html", 1440, 1.0)])
    card = _DEVICE_CARD
    url = f"/v2/device/r5/retire?back=overview&reason={quote(RS.REASON)}"
    import app as A
    with browser.Served(A.app) as served:
        with _DevicePage(served, 1440, 1.0) as p:
            p.open("/v2/device/r5")
            p.swap(url, f"{card} && {card}.querySelector('.op-gates')")
            p.shot("device-retire-refused")
        RS._export(page)
        # The phone first: the desk's confirm retires r5.
        for width, scale in ((390, 2.0), (1440, 1.0)):
            with _DevicePage(served, width, scale) as p:
                p.open("/v2/device/r5")
                p.swap(url, f"{card} && {card}.querySelector('.op-confirm')")
                p.shot("device-retire")
                if width == 1440:
                    RV._targets(monkeypatch, tmp_path, [("r4", "192.0.2.14")])
                    p.click("#device-op .op-confirm",
                            f"{card} && /What happened/.test({card}.textContent)")
                    p.shot("device-retire-result")


# --- C650 group C: device tabs overview, ask ---

def test_tab_ask(tmp_path, monkeypatch):
    """tab:ask beside board A (ReadsAsk: idle, refused as typed, the answer, the comparison,
    the device held), E (ReadsPhone, 390), C582's reason field (ReadsReasonC582) and T2-A to
    T2-D (Tier2Privileged: the card's choose, preview, result and changes-nothing states), on
    test_device_v2's lab (r3), the device faked at the connection seam answering from r3's real
    captures (tests/test_ask_the_device's and tests/test_privileged's). The comparison's
    earlier answer is r3's `show ip ospf neighbor` capture with one neighbour's state edited
    (FULL/BDR to 2WAY/DROTHER), said so."""
    from urllib.parse import quote

    from tests import browser
    from tests import test_ask_the_device as TA
    from tests import test_privileged as TP

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = _c_device_lab(tmp_path, monkeypatch)
    from modules.nsot import device_ops, reads
    dev = TA.Device()
    ospf = TA._text("operational", "r3__show_ip_ospf_neighbor.txt")
    monkeypatch.setattr("modules.commands.run_device_command",
                        lambda conn, c, **kw: conn.answer(c))
    who = "operator@example.com"
    dev.answers["show ip ospf neighbor"] = ospf.replace("200   FULL/BDR    ",
                                                        "200   2WAY/DROTHER")
    reads.run("Lab", ["r3"], ["show ip ospf neighbor"], who, session=dev)
    dev.answers["show ip ospf neighbor"] = ospf
    done = reads.run("Lab", ["r3"], ["show ip ospf neighbor"], who, session=dev)["id"]
    # A read asked while r3 is held: since C3832 it runs beside the hold and is answered, so
    # `tab-ask-held` draws an answer where the board draws a held notice (C4501).
    with device_ops.hold("Lab", "r3", "deploy", "a-person@example.com", detail="a deploy"):
        held = reads.run("Lab", ["r3"], ["show ip interface brief"], who, session=dev)["id"]
    base = "/v2/device/r3?tab=ask"
    import app as A
    with browser.Served(A.app) as served:
        _shoot("tab-ask", "ReadsAsk.dc.html", lambda w: base, served,
               widths=((1440, 1.0), (1280, 1.0)))
        _shoot("tab-ask-refused", "", lambda w: base + "&command=" + quote(
            "show running-config | redirect flash:x"), served, widths=((1440, 1.0),))
        _shoot("tab-ask-answer", "ReadsPhone.dc.html", lambda w: f"{base}&run={done}", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("tab-ask-compare", "", lambda w: f"{base}&run={done}&compare=" + quote(
            "show ip ospf neighbor"), served, widths=((1440, 1.0), (390, 2.0)))
        _shoot("tab-ask-held", "", lambda w: f"{base}&run={held}", served,
               widths=((1440, 1.0),))
        _shoot("tab-ask-reason", "ReadsReasonC582.dc.html", lambda w: base + "&command=" + quote(
            "send log 1 MERCURY TEST alert rule check"), served, widths=((1440, 1.0), (390, 2.0)))
        # Tier 2 (T2-A to T2-D): the card as its Actions row opens it, in place of the tab.
        t2 = TP.t2.__wrapped__(lab_, monkeypatch)
        s = t2["session"]
        s.reads["show interfaces GigabitEthernet2"] = [TP.COUNTERS_BEFORE, TP.COUNTERS_BEFORE,
                                                       TP.COUNTERS_AFTER]
        s.sends["clear counters GigabitEthernet2"] = TP.P.COUNTERS_PROMPT
        s.reads["show debugging"] = TP._cap(TP.OPS, "r2__show_debugging.txt")
        run = reads.run("Lab", ["r3"], ["show interfaces GigabitEthernet2"], who,
                        session=s)["id"]
        dbg = reads.run("Lab", ["r3"], ["show debugging"], who, session=s)["id"]
        op = "/v2/device/r3?op=privileged&list=Lab"
        cc = "&key=clear-counters&arg=GigabitEthernet2"
        _shoot("tab-ask-t2-choose", "Tier2Privileged.dc.html", lambda w: op, served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("tab-ask-t2-preview", "", lambda w: f"{op}{cc}&run={run}", served,
               widths=((1440, 1.0), (390, 2.0)))
        _shoot("tab-ask-t2-nothing", "", lambda w: f"{op}&key=undebug-all&arg=&run={dbg}",
               served, widths=((1440, 1.0),))
        h = TP.P.plan("Lab", "r3", "clear-counters", "GigabitEthernet2")["hash"]
        rec = TP.P.apply("Lab", "r3", "clear-counters", "GigabitEthernet2", actor=who,
                         confirmed_hash=h, reason=TP.REASON)
        _shoot("tab-ask-t2-result", "", lambda w: f"{op}{cc}&result={rec['id']}", served,
               widths=((1440, 1.0), (390, 2.0)))


def _c_device_lab(tmp_path, monkeypatch):
    """Group C's lab: tests/test_device_v2's (r3 with r2's real config as its committed golden,
    Grafana's captured dashboards stored by the real reader, r3 answering), its fixture's body
    run directly (the module's `lab` is Save's)."""
    from tests import test_device_v2 as D
    gen = D.lab.__wrapped__(tmp_path, monkeypatch)
    return next(gen)


def test_tab_overview(tmp_path, monkeypatch):
    """tab:overview beside Device (its content under the tabs), DevicePhone, and the folded
    boards (DeviceOverviewFolded, PhoneFolded), on the browser layout test's lab (tests/
    test_profile_apply's: r2's real configuration as its golden and its parsed intent
    committed; r6 in its real shape), r2 answering in the reachability store; then r6 with
    `cdp run` in its golden and not in its intent (tests/test_overview_intent's case)."""
    from tests import browser
    from tests import test_device_v2 as D
    from tests import test_overview_intent as O
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    now = time.time()
    iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - s))  # noqa: E731
    D._store("reachability", {"devices": {
        a: {"answering": True, "since": iso(86400 * 2), "checked_at": iso(4),
            "last_result": "answered"} for a in (L.R2["ip"], L.R6["ip"])}}, at=iso(4))
    O._give_r6(lab_, "cdp run\n")
    # C4036: the world registers its list, as every network a page serves is registered, so the
    # Overview's saved actions slot draws its card, not "Couldn't load this view".
    monkeypatch.setattr("modules.nsot.listref._registry", lambda: {"Lab": "lab"})
    import app as A
    slot = lab_["client"].get("/v2/saved-plans/device/r2/actions?list=Lab")
    assert slot.status_code == 200, slot.get_data(as_text=True)[:300]
    with browser.Served(A.app) as served:
        _shoot("tab-overview", "redesign/Device.dc.html", lambda w: "/v2/device/r2", served,
               widths=((1440, 1.0), (1280, 1.0)))
        _shoot("tab-overview", "redesign/DevicePhone.dc.html", lambda w: "/v2/device/r2",
               served, widths=((390, 2.0),))
        _shoot("tab-overview-folded", "redesign/DeviceOverviewFolded.dc.html",
               lambda w: "/v2/device/r6", served, widths=((1440, 1.0),))
        _shoot("tab-overview-folded", "redesign/PhoneFolded.dc.html",
               lambda w: "/v2/device/r6", served, widths=((390, 2.0),))


def test_tab_overview_drift(tmp_path, monkeypatch):
    """C342 (board C342Drift, 1440) beside r3's Overview on test_device_v2's lab: the REAL drift
    run with two minimal edits of r2's real configuration (tests/test_drift_overview's), the
    Drift row closed, then opened (the kept lines masked, s3's real log lines as r3's, the three
    choices); then the drift record unreadable."""
    from tests import browser
    from tests import test_device_v2 as D
    from tests import test_drift_overview as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = D.lab_setup(tmp_path, monkeypatch)
    next(lab_)
    T._drift(monkeypatch)
    T.loki.__wrapped__(monkeypatch)
    T._at_the_corpus(monkeypatch)
    monkeypatch.setattr("modules.device_page._epoch", lambda iso: None)
    from modules import drift_check
    state = drift_check._state_file("Lab")
    with open(state, encoding="utf-8") as fh:
        good = fh.read()

    def write(text, b):
        with open(state, "w", encoding="utf-8") as fh:
            fh.write(text)
        b.go(served.url("/v2/device/r3?list=Lab"))

    def closed(b):
        write(good, b)

    def unreadable(b):
        write('{"last_result": {"drifted_devices": [', b)

    states = [("closed", closed, "document.querySelector('details.drift-open')"),
              ("open", "document.querySelector('details.drift-open').open = true",
               "document.querySelector('.drift-parts')"),
              ("unreadable", unreadable, "document.querySelector('.check-unreadable')")]
    import app as A
    with browser.Served(A.app) as served:
        _d_walk("tab-overview-drift", served, "/v2/device/r3?list=Lab", states,
                boards=(("C342Drift.dc.html", 1440),),
                widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))


# --- C650 group D: tab intent, tab history, history ---

_D_SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _d_walk(name, served, url, states, boards=(),
            widths=((1440, 1.0), (1280, 1.0), (390, 2.0))):
    """Group D's walk: at each width, the boards drawn at that width (each board a (file,
    width) pair), then the page at *url* and, in turn, each state of *states* (label, a JS
    step run on the page, a Python step given the browser, or None; a JS condition that says
    the state is drawn; or a function of the width giving them), each shot as
    `<name>-<label>-page-<width>.png`."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as bs:
        for width, scale in widths:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                for board, at in boards:
                    if at != width:
                        continue
                    b.go(bs.url(board))
                    _full(b, os.path.join(OUT, f"{name}-board-{board.split('/')[-1][:-8]}-"
                                               f"{width}.png"))
                if not url:
                    continue
                b.go(served.url(url))
                for label, step, drawn in (states(width) if callable(states) else states):
                    if callable(step):
                        step(b)
                    elif step:
                        b.js(step + "; return 1")
                    b.wait_for(f"return ({drawn}) && {_D_SETTLED}", 20)
                    time.sleep(0.3)
                    if width < 480:
                        b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                             f"document.body.style.maxWidth = '{width}px'; return 1")
                    _full(b, os.path.join(OUT, f"{name}-{label}-page-{width}.png"))


def test_device_onboard_kept(tmp_path, monkeypatch):
    """C3177: an onboarding Verify's kept card on the device's page, opened as its History
    row's Open the card opens it, beside the device page's result-card board (DevCaptureResult,
    1440: the op card's frame); on test_device_v2's lab, r3's Verify recorded by the real
    recorder, one that onboarded and one that stopped at rotate."""
    from modules.nsot import onboard
    from tests import browser
    from tests import test_device_v2 as DV
    from tests.test_onboard_run_results import _steps

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    world = next(gen)
    try:
        import app as A
        ids = {}
        for label, ok in (("onboarded", True), ("stopped", False)):
            rec = onboard.record_run(world["repo"], "verify", "Lab", "r3", "alex@example.com", {
                "ok": ok, "steps": _steps(len(onboard.PHASE_TWO_STEPS) if ok else 2),
                "mgmt_ip": "192.0.2.13", "promoted": ok,
                "reason": "" if ok else "the credential rotation was refused",
                "golden": {"commit": "abc1234def5678" if ok else ""},
                "verify": {"state": "answered", "credential_source": "one-time"}})
            ids[label] = onboard.run_id(rec["row"])
        card = "document.querySelector('#device-op')"
        hist = "/v2/device/r3/history?list=Lab"
        with browser.Served(A.app) as served:
            # Each card opened by pressing its History row's own link, as a person does.
            _d_walk("device-onboard-kept", served, hist, [
                ("onboarded", f"document.querySelector('a[href*=\"{ids['onboarded']}\"]')"
                              ".click()",
                 f"!!{card} && /Onboarding of r3/.test({card}.textContent)")],
                boards=(("DevCaptureResult.dc.html", 1440),))
            _d_walk("device-onboard-kept", served, hist, [
                ("stopped", f"document.querySelector('a[href*=\"{ids['stopped']}\"]').click()",
                 f"!!{card} && /Stopped at rotate/.test({card}.textContent)")])
    finally:
        next(gen, None)


def test_tab_intent(monkeypatch, tmp_path):
    """C650 group D, tab:intent: H, the one intent editor (boards DevIntentEdit,
    DevIntentFields, DevIntentStates, DevIntentDiffs; 7.4 Fleet page) beside r2's Intent tab on
    the browser layout test's lab (tests/test_profile_apply's: r2's captured configuration, its
    intent parsed from it): the read-only card, Edit opened and checked, a description edited,
    an error typed, then committed; and, apart, intent moved under an open edit."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    from modules.nsot import intent_edit
    opened = intent_edit.open_doc("Lab", "r2")
    text = opened["yaml"]
    assert "description: " in text, text[:400]
    # The extraction records r2's syslog block as the device holds it, with no heartbeat
    # (C490); an authored document carries it whole, so it is given one first, as a person
    # does in tests/test_intent_editor_v2's browser walk.
    fixed = (text.replace("heartbeat: 0", "heartbeat: 300") if "heartbeat: 0" in text
             else text.replace("  syslog:\n", "  syslog:\n    heartbeat: 300\n", 1))
    got = intent_edit.commit("Lab", "r2", fixed, "the syslog heartbeat", opened["base"],
                             "operator@example.com")
    assert got["ok"], got
    ta = "var t = document.querySelector('#ie-text'); "
    typed = ("t.dispatchEvent(new Event('input', {bubbles: true}))")
    checked = ("!!document.querySelector('#ie-check .ie-col, #ie-check .ie-err')")

    def edit(width):
        # Loopback0's description, a value of its own at each width (each width commits).
        return (ta + "t.value = t.value.replace(/description: mgmt identity.*/, "
                     f"'description: mgmt identity w{width}'); " + typed)

    def edited(width):
        return (f"!!document.querySelector('#ie-check .ie-col') && /identity w{width}/"
                ".test(document.querySelector('#ie-check').textContent)")

    bad = (ta + "t.value = t.value.replace(/\\n/, '\\nshutdown: [yes please\\n'); " + typed)
    unbad = (ta + "t.value = t.value.replace('\\nshutdown: [yes please', ''); " + typed)
    # C2061: a VLAN added to r2, a router whose VLAN database is neither declared nor
    # measured here: the check's failing row and the Commit waiting; then taken out again.
    vlan_row = "document.querySelector('#ie-check [data-check=\"vlan-database\"]')"
    vlan = (ta + "window.__noVlan = t.value; "
                 "var v = \"vlans:\\n- extra: []\\n  id: '40'\\n  name: GUESTS\"; "
                 "t.value = /^vlans: \\[\\]$/m.test(t.value) "
                 "? t.value.replace(/^vlans: \\[\\]$/m, v) : t.value + '\\n' + v + '\\n'; "
            + typed)
    unvlan = ta + "t.value = window.__noVlan; " + typed
    commit = ("document.querySelector('#intent-form input[name=summary]').value = "
              "'the uplink\\'s real description'; "
              "document.querySelector('#intent-form button[data-op=\"edit-intent\"]').click()")

    def states(width):
        return [
            # The tab opens on its Sections view (its YAML view draws `.intent-doc`).
            ("view", None, "!!document.querySelector('#intent [data-intent-sections], "
                           "#intent .intent-doc')"),
            ("open", "document.querySelector('.card-head a[data-op=\"edit-intent\"]').click()",
             checked),
            ("edited", edit(width), edited(width)),
            ("error", bad, "!!document.querySelector('#ie-check .ie-err')"),
            ("fixed", unbad, edited(width)),
            ("vlan", vlan, f"!!{vlan_row} && document.querySelector('#ie-commit button')"
                           ".disabled"),
            ("unvlan", unvlan, f"{edited(width)} && !{vlan_row} && "
                               "!document.querySelector('#ie-commit button').disabled"),
            ("done", commit, "/Committed to r2's intent/.test(document.body.textContent)"),
        ]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("tab-intent", served, "/v2/device/r2?tab=intent", states,
                boards=(("DevIntentEdit.dc.html", 1440), ("DevIntentFields.dc.html", 1440),
                        ("DevIntentStates.dc.html", 1440), ("DevIntentDiffs.dc.html", 1440)))

        # C1428 (board intent-jump): the editor with an interface chosen in Jump to, its item's
        # first line at the top of the text, beside the board at 1280 and the phone.
        def jump(b):
            b.wait_for(f"return {checked} && {_D_SETTLED}", 20)
            b.js("var s = document.getElementById('ie-jump');"
                 "s.dispatchEvent(new FocusEvent('focusin', {bubbles: true}));"
                 "var o = Array.from(s.options).filter(function (o) {"
                 " return o.text.indexOf('Interfaces \\u203a ') === 0; }).pop();"
                 "s.value = o.value; s.dispatchEvent(new Event('change', {bubbles: true}));"
                 "return 1")
        _shoot("tab-intent-jump", "intent-jump.html",
               lambda w: "/v2/device/r2?tab=intent&edit=1", served, act=jump)
        # Intent moved under an open edit (board H's state 3): another person commits a
        # different line between the open and the commit.
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
            b.go(served.url("/v2/device/r2?tab=intent&edit=1"))
            b.wait_for(f"return {checked} && {_D_SETTLED}", 20)
            opened = intent_edit.open_doc("Lab", "r2")
            theirs = opened["yaml"].replace("domain_name: example.com",
                                            "domain_name: lab.example", 1)
            assert theirs != opened["yaml"]
            assert intent_edit.commit("Lab", "r2", theirs, "their change", opened["base"],
                                      "other@example.com")["ok"]
            b.js(edit(1) + "; return 1")
            b.wait_for(f"return {edited(1)} && {_D_SETTLED}", 20)
            b.js(commit + "; return 1")
            b.wait_for(f"return /not saved/.test(document.body.textContent) && {_D_SETTLED}",
                       20)
            _full(b, os.path.join(OUT, "tab-intent-moved-page-1440.png"))
        # C884: a commit deleting a line r2 holds, which a merge-only deploy keeps: the
        # deploy's lines, and apart, the line only r2 holds with Remove lines (Mode B)… beside
        # it. C4730: the line is the s4 uplink's description, which no walk above changes; a
        # deleted line is named kept only where r2 still holds it (C4305), and the first walk
        # left Loopback0's description in intent as r2 never held it ("… w390").
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
            b.go(served.url("/v2/device/r2?tab=intent&edit=1"))
            b.wait_for(f"return {checked} && {_D_SETTLED}", 20)
            b.js(ta + "t.value = t.value.replace(/description: s4 Gi1\\/0 - VLAN 100 CORE.*/, "
                      "\"description: ''\"); " + typed + "; return 1")
            b.wait_for("return !!document.querySelector('#ie-check .ie-keep') && "
                       + _D_SETTLED, 20)
            b.js(commit + "; return 1")
            b.wait_for("return /What a deploy keeps/.test(document.body.textContent) && "
                       + _D_SETTLED, 20)
            _full(b, os.path.join(OUT, "tab-intent-departs-page-1440.png"))


def _d_history_lab(tmp_path, monkeypatch):
    """r3's records on tests/test_device_v2's lab, written by the real paths as
    tests/test_device_history_v2 writes them: its golden (r2's real configuration, Source:
    capture), an intent commit, a deploy receipt and a failed one. Returns the lab's
    generator, to be closed after the shots."""
    from tests import test_device_history_v2 as H
    from tests import test_device_v2 as DV

    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    lab_ = next(gen)
    H._intent_commit(lab_)
    H._receipt(outcome="failed", reason="verify did not pass: 1 line not read back",
               at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5)))
    H._receipt(at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 9)))
    return gen


_D_ROWS = "!!document.querySelector('.hist-tl details.tl-row')"
_D_OPEN = "document.querySelector('.hist-tl details.tl-row').open = true"


def test_monitoring_alerts_explain(tmp_path, monkeypatch):
    """P1's Alerts tab (PHASE8_PLAN 15.9) beside its board, owed since 15.12 and drawn
    2026-10-26 (`AlertsExplain.dc.html`, 1440): tests/v2_context.py's `_alert_evidence` set-up
    (r3's real heartbeat instance and a silenced syslog instance firing, each pack built by the
    real trigger over the Loki and Prometheus captures), on test_device_v2's lab; the tab, the
    first card opened, and Explain pressed with hosted AI allowed and an answer planted."""
    import json as _json
    import tempfile

    from modules import evidence_pack as EP
    from modules import history_logq as Q
    from modules import reader_job, settings_schema
    from modules.ai import anthropic_adapter, calls, gateway
    from modules.readers import grafana_alerts as G
    from tests import browser
    from tests import test_device_v2 as DV
    from tests import test_evidence_pack as T
    from tests import test_grafana_reader as GR

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    next(gen)
    folder = tempfile.mkdtemp(prefix="nmas-shots-packs-", dir=str(tmp_path))
    monkeypatch.setattr(EP, "_path", lambda: os.path.join(folder, "evidence_packs.jsonl"))
    monkeypatch.setattr(EP, "_alert_stores", lambda: ["grafana-alerts-walk"])
    monkeypatch.setattr(reader_job, "store_path",
                        lambda name: os.path.join(folder, "readers", f"{name}.json"))
    monkeypatch.setattr(Q, "_client", lambda *a, **k: T.DeviceLoki())
    T._prometheus(monkeypatch)
    os.makedirs(os.path.join(folder, "readers"))
    value = T._alerts(heartbeat=True)
    view, am = GR.silenced_syslog()
    value["instances"] += G.parse(GR.load("ruler"), view, am, GR.READ_AT,
                                  silences=[GR.SILENCE])["instances"]
    with open(reader_job.store_path("grafana-alerts-walk"), "w", encoding="utf-8") as fh:
        _json.dump({"last_good": {"value": value, "value_at": "2026-10-15T08:24:00Z"}}, fh)
    # A deploy's receipt in each device's History before the alert (the shape History's own
    # reader returns, as tests/v2_context.py's `_alert_evidence` plants it), so the card draws
    # who made a change a hypothesis cites (WHO, guaranteed in code, merged 2026-10-29).
    from modules import history_sources as HS
    receipt = {"at": "2026-10-15T08:10:00Z", "kind": "receipt",
               "what": "Interface description sent: deployed",
               "who_short": "operator@example.com", "outcome": "deployed",
               "sha": "0123456789abcdef", "detail": "1 line(s) sent", "verified": "access"}
    monkeypatch.setattr(HS, "timeline", lambda ref, host, **k: {
        "events": [dict(receipt)], "errors": [], "total": 1})
    assert EP.after_alerts_read(clock=lambda: T.NOW)
    pack = EP.read()["rows"][-1]
    cite = next(s["ref"] for s in pack["sections"] if s["name"] == "alert")
    # Three hypotheses (board AlertsExplain revised 2026-10-29, "the answer card first"): the
    # card's Most likely cause, and its Other possibilities collapsed.
    answer = {"outcome": "answer", "rationale": "The heartbeat stopped while the device was up.",
              "hypotheses": [{"claim": "The device stopped sending its heartbeat.",
                              "evidence_refs": [cite],
                              "confirm_with": "show logging | include HEARTBEAT"},
                             {"claim": "The collector stopped receiving it.",
                              "evidence_refs": [cite], "confirm_with": "show logging"},
                             {"claim": "The alert rule's window is shorter than the cadence.",
                              "evidence_refs": [cite], "confirm_with": "show clock"}],
              "checked": [], "needs_human": True, "why_not": ""}
    # r3's pack holds the receipt in its History: an answer whose Most likely cause cites it
    # and names no one, so Mercury adds who (the `who` state below).
    r3_pack = next(p for p in EP.read()["rows"] if p.get("device") == "r3")
    r3_hist = next(p["ref"] for s in r3_pack["sections"] if s["name"] == "history"
                   for p in s.get("pieces") or [] if p.get("kind") == "receipt")
    with_who = {"outcome": "answer", "rationale": "A deploy reached r3 before its heartbeat "
                                                  "stopped.",
                "hypotheses": [{"claim": "A recorded change on the device preceded the stop.",
                                "evidence_refs": [r3_hist],
                                "confirm_with": "show archive log config all"},
                               {"claim": "The device stopped sending its heartbeat.",
                                "evidence_refs": [r3_hist], "confirm_with": "show logging"}],
                "checked": [], "needs_human": True, "why_not": ""}
    # C2122: an answer naming r3 that cites only the observer's pieces (r3's pack holds them,
    # none of them r3's), so Mercury cites r3's alert for it under "cited by Mercury".
    observer = [p["ref"] for s in r3_pack["sections"] if s["name"] == "observer"
                for p in s.get("pieces") or []][:2]
    assert observer, "r3's pack holds no observer piece to cite"
    by_mercury = {"outcome": "answer", "rationale": "The collector was busy when r3's heartbeat "
                                                    "went missing.",
                  "hypotheses": [{"claim": "The collector missed r3's heartbeat while loaded.",
                                  "evidence_refs": observer, "confirm_with": "show logging"}],
                  "checked": [], "needs_human": True, "why_not": ""}
    planted = {"answer": answer}
    allowed = {"ai_hosted": {"by": "operator@example.com", "at": "2026-10-25T05:00:00Z",
                             "reason": "the shot's planted answer"}, "ai_cap_usd_per_day": 1.5}
    real_get = settings_schema.get_setting
    monkeypatch.setattr(settings_schema, "get_setting",
                        lambda k, d=None: allowed[k] if k in allowed else real_get(k, d))
    monkeypatch.setattr(gateway, "_api_key", lambda: "sk-planted-shot-key-0123456789")
    monkeypatch.setattr("modules.ai.controls._key_set", lambda: True)
    monkeypatch.setattr(calls, "_path", lambda: os.path.join(folder, "ai_calls.jsonl"))
    monkeypatch.setattr(anthropic_adapter, "send", lambda body, key, **kw: anthropic_adapter.Reply(
        status=200, body={"content": [{"type": "text", "text": _json.dumps(planted["answer"])}],
                          "stop_reason": "end_turn",
                          "usage": {"input_tokens": 4000, "output_tokens": 200}},
        attempts=1, latency_s=0.5))
    card = "document.querySelector('details.pack-card')"
    r3 = ("[...document.querySelectorAll('details.pack-card')].find(d => "
          "/NMAS heartbeat missing: r3/.test(d.querySelector('summary').textContent))")
    try:
        import app as A
        from modules.ai import explain_answers
        _d_walk("alerts-explain", None, "", [], boards=(("AlertsExplain.dc.html", 1440),),
                widths=((1440, 1.0),))
        with browser.Served(A.app) as served:
            def fresh(b):
                # Each width starts with no answer kept (C1853), so its first press is Explain.
                if os.path.exists(explain_answers._path()):
                    os.remove(explain_answers._path())
                planted["answer"] = answer
                b.go(served.url("/v2/monitoring/alerts"))

            def who(b):
                # r3's card opened and explained: Most likely cause cites the receipt in its
                # History and names no one, so Mercury's who is drawn under its chip.
                planted["answer"] = with_who
                b.wait_for(f"return !!{r3}", 20)
                b.js(f"{r3}.open = true; return 1")
                b.wait_for(f"return !!{r3}.querySelector('[data-op=\"alert-evidence\"]')", 20)
                b.js(f"{r3}.querySelector('[data-op=\"alert-evidence\"]').click(); "
                     f"{r3}.scrollIntoView(); return 1")

            def mercury(b):
                # r3's card explained again: the answer names r3 and cites only the
                # observer's pieces, so Mercury's citation of r3's alert is drawn under
                # "cited by Mercury" (C2122).
                planted["answer"] = by_mercury
                b.js(f"{r3}.querySelector('[data-op=\"alert-evidence\"]').click(); "
                     f"{r3}.scrollIntoView(); return 1")

            def reopened(b):
                # The page drawn again and the card opened: the answer kept with the pack is
                # drawn with nothing sent, and the button is Explain again.
                b.go(served.url("/v2/monitoring/alerts"))
                b.wait_for(f"return !!{card}", 20)
                b.js(f"{card}.open = true; return 1")
            _d_walk("alerts-explain", served, "/v2/monitoring/alerts", [
                ("tab", fresh, f"!!{card}"),
                ("open", f"{card}.open = true",
                 f"!!{card}.querySelector('[data-op=\"alert-evidence\"]')"),
                ("explained", f"{card}.querySelector('[data-op=\"alert-evidence\"]').click()",
                 f"/The device stopped sending its heartbeat/.test({card}.textContent)"),
                # A citation chip pressed: its section opened, its piece highlighted.
                ("cited", f"{card}.querySelector('.answer-likely a.cite-chip').click()",
                 f"!!{card}.querySelector('.cite-hit')"),
                ("kept", reopened,
                 f"/kept with the pack/.test({card}.textContent) && "
                 f"/Explain again/.test({card}.textContent)"),
                ("who", who, f"/who, added by Mercury/.test({r3}.textContent)"),
                ("mercury", mercury,
                 f"!!{r3}.querySelector('.explain-mercury-cites .mercury-cite"
                 f"[data-device=\"r3\"]')")],
                widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    finally:
        next(gen, None)


def test_monitoring_alerts_sdn_evidence(tmp_path, monkeypatch):
    """C1867: an SDN detection's evidence on Monitoring › Alerts beside board AlertsSdnEvidence
    (1440; a revision of P1's AlertsExplain, signed off under the Phase 7 mode 2026-10-28), on
    tests/test_sdn_evidence_v2.py's data: tests/test_sdn_v2.py's lab (Default's `lab-controller`
    over Ryu 4.34's capture, the SDN reader run), its unauthorised drop flow detected over the
    same capture (its effect naming Mercury's meter flow, meter 1 as the reader read it), and
    three packs built from the Lab 8 run's recorded cases (the walk's displaced flow and its
    flood, and the IPv6 flood on s2, whose switch the reader does not hold). The tab, then every
    card opened."""
    from modules import evidence_pack as EP
    from modules.sdn import closed_loop as CL
    from modules.sdn import detect as D
    from tests import browser
    from tests.test_sdn_connections import make_networks
    from tests.test_sdn_evidence_v2 import walk_pack
    from tests.test_sdn_v2 import make_lab, store_read

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    make_lab(make_networks(tmp_path, monkeypatch), monkeypatch)
    monkeypatch.setattr(EP, "_alert_stores", lambda: [])
    store_read(clock=lambda: time.time() - 30)
    got = CL.collect_threat_data("Default", 1.0, sleep=lambda s: None,
                                 now=lambda: time.time() - 240)
    assert D.observe("Default", got, values=dict(D.THRESHOLDS))["fired"]
    walk_pack("walk-unauthorised-s1")
    walk_pack("walk-flood-1-s1")
    walk_pack("flood-v6-s2", cases="held_out")
    details = "document.querySelectorAll('details.pack-card, details.evidence')"
    cards = "document.querySelectorAll('details.pack-card')"
    import app as A
    _d_walk("alerts-sdn", None, "", [], boards=(("AlertsSdnEvidence.dc.html", 1440),),
            widths=((1440, 1.0),))
    with browser.Served(A.app) as served:
        _d_walk("alerts-sdn", served, "/v2/monitoring/alerts", [
            ("tab", None, f"{cards}.length >= 4"),
            ("open", f"{details}.forEach(d => d.open = true)",
             f"[...{cards}].every(d => d.querySelector('[data-ref=\"sdn\"]'))")],
            widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))


def test_monitoring_alerts_history(tmp_path, monkeypatch):
    """Monitoring › Alerts › History (board P1-H, `AlertsHistory.dc.html`, 1440; the alert
    history, 2026-10-26) on test_device_v2's lab with tests/test_evidence_pack.py's inventory
    (r1, r2, r3): the captured state history of 21 Oct, 01:00 to 03:00 UTC, backfilled by the
    real recorder; the tab; the heartbeat group opened on r2's past alert (no pack); and Build
    evidence pressed, its rebuilt pack drawn in place over the Loki and Prometheus captures."""
    import tempfile

    from modules import alert_history as H
    from modules import evidence_pack as EP
    from modules import history_logq as Q
    from tests import browser
    from tests import test_device_v2 as DV
    from tests import test_evidence_pack as T
    from tests.test_alert_history import _backfill, load

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    next(gen)
    folder = tempfile.mkdtemp(prefix="nmas-shots-history-", dir=str(tmp_path))
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(d) for d in T.DEVICES])
    monkeypatch.setattr(EP, "_path", lambda: os.path.join(folder, "evidence_packs.jsonl"))
    monkeypatch.setattr(H, "_path", lambda: os.path.join(folder, "alert_history.jsonl"))
    monkeypatch.setattr(H, "_networks", lambda: {"grafana-alerts": ["Lab"]})
    monkeypatch.setattr(H, "_firing_now", lambda: set())
    monkeypatch.setattr(Q, "_client", lambda *a, **k: T.DeviceLoki())
    T._prometheus(monkeypatch)
    assert _backfill(load("annotations_firing"))["added"] == 93
    group = ("[...document.querySelectorAll('details.ah-group')].find(g => "
             "/NMAS heartbeat missing/.test(g.querySelector('summary').textContent))")
    row = f"[...{group}.querySelectorAll('details.ah-row')].find(r => /r2/.test(r.textContent))"
    try:
        import app as A
        _d_walk("alerts-history", None, "", [], boards=(("AlertsHistory.dc.html", 1440),),
                widths=((1440, 1.0),))
        with browser.Served(A.app) as served:
            _d_walk("alerts-history", served, "/v2/monitoring/alerts/history?range=all&show=all", [
                ("tab", None, "!!document.querySelector('details.ah-group')"),
                # At 1440 r2's alert has no pack: Build evidence is drawn, then pressed. At the
                # later widths the pack it built is kept (frozen), so the row opens on it.
                ("open", f"{group}.open = true; {row}.open = true",
                 f"!!({row}.querySelector('[data-op=\"alert-history\"]') || "
                 f"/rebuilt afterwards/.test({row}.textContent))"),
                ("built", f"const b = {row}.querySelector('[data-op=\"alert-history\"]'); "
                          "if (b) b.click()",
                 f"/rebuilt afterwards/.test({row}.textContent)")],
                widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    finally:
        next(gen, None)


def test_monitoring_alerts_history_rebuild(tmp_path, monkeypatch):
    """Build again (C1862) on History, beside board P1-H (`AlertsHistory.dc.html`, 1440), which
    draws no such control: test_monitoring_alerts_history's lab, with r2's past alert keeping a
    pack of schema 4 (tests/test_evidence_pack_rebuild.py's `_as_schema_4`: Build evidence's own
    pack less the section schema 5 added). The row opened on it (Build again offered), Build
    again pressed (the pack built again drawn in place, naming the one it was built from), and
    Show it pressed (the kept pack, saying it was built again). At each later width the pack is
    put back as schema 4 alone, so each width draws the three states."""
    import tempfile

    from modules import alert_history as H
    from modules import evidence_pack as EP
    from modules import history_logq as Q
    from tests import browser
    from tests import test_device_v2 as DV
    from tests import test_evidence_pack as T
    from tests.test_alert_history import _backfill, load
    from tests.test_evidence_pack_rebuild import _as_schema_4

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    next(gen)
    folder = tempfile.mkdtemp(prefix="nmas-shots-rebuild-", dir=str(tmp_path))
    store = os.path.join(folder, "evidence_packs.jsonl")
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(d) for d in T.DEVICES])
    monkeypatch.setattr(EP, "_path", lambda: store)
    monkeypatch.setattr(H, "_path", lambda: os.path.join(folder, "alert_history.jsonl"))
    monkeypatch.setattr(H, "_networks", lambda: {"grafana-alerts": ["Lab"]})
    monkeypatch.setattr(H, "_firing_now", lambda: set())
    monkeypatch.setattr(Q, "_client", lambda *a, **k: T.DeviceLoki())
    T._prometheus(monkeypatch)
    assert _backfill(load("annotations_firing"))["added"] == 93
    e = next(x for x in H.episodes(H.read()["rows"])
             if x["rule"] == "NMAS heartbeat missing: r2")
    old = _as_schema_4(EP.build_for_episode(dict(e, fired_at=e["started_at"]),
                                            actor="operator@example.com"))

    url = "/v2/monitoring/alerts/history?range=all&show=all"
    group = ("[...document.querySelectorAll('details.ah-group')].find(g => "
             "/NMAS heartbeat missing/.test(g.querySelector('summary').textContent))")
    row = f"[...{group}.querySelectorAll('details.ah-row')].find(r => /r2/.test(r.textContent))"
    try:
        import app as A
        _d_walk("alerts-history-rebuild", None, "", [],
                boards=(("AlertsHistory.dc.html", 1440),), widths=((1440, 1.0),))
        with browser.Served(A.app) as served:
            def older(b):
                # The schema-4 pack alone, then the tab drawn again over it.
                if os.path.exists(store):
                    os.remove(store)
                assert EP.record(old)["ok"]
                b.go(served.url(url))
            _d_walk("alerts-history-rebuild", served, url, [
                        ("older", older, "!!document.querySelector('details.ah-group')"),
                        ("offered", f"{group}.open = true; {row}.open = true",
                         f"!!{row}.querySelector('form.pack-rebuild button')"),
                        # Its response names `alerts`, so the list is asked again after the
                        # answer; with the row open that redraw is paused (C1852): shot once
                        # it has been held, the row saying so, nothing in flight.
                        ("rebuilt", "window.__list = document.getElementById('alert-history'); "
                                    f"{row}.querySelector('form.pack-rebuild button').click()",
                         "document.getElementById('alert-history') === window.__list && "
                         "window.__list.getAttribute('data-held') === '1' && "
                         f"({row}.querySelector('.pack') || {{}}).getAttribute && "
                         f"{row}.querySelector('.pack').getAttribute('data-pack') === "
                         f"'{old['id']}-s{EP.SCHEMA}'"),
                        ("kept", f"{row}.querySelector('.pack-lineage button').click()",
                         f"{row}.querySelector('.pack').getAttribute('data-pack') === "
                         f"'{old['id']}'")],
                    widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    finally:
        next(gen, None)


def test_tab_intent_secrets(monkeypatch, tmp_path):
    """Board H-S (`DevIntentSecrets.dc.html`, 1440; approved 2026-11-01, C235) beside r2's
    Intent tab on the browser layout test's lab (test_tab_intent's: r2's intent parsed from its
    captured configuration), given an account `lab` first, committed as a person does: the
    Secret references card, Set value… opened for `lab`, then the value stored."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    from modules.nsot import intent_edit
    opened = intent_edit.open_doc("Lab", "r2")
    text = opened["yaml"]
    account = ("- name: lab\n  privilege: 15\n  secret_kind: secret\n"
               "  secret_ref: user_lab_secret\n")
    assert "\nusers:\n" in text, text[:200]
    # The syslog heartbeat first, as test_tab_intent gives it (C490).
    text = (text.replace("heartbeat: 0", "heartbeat: 300") if "heartbeat: 0" in text
            else text.replace("  syslog:\n", "  syslog:\n    heartbeat: 300\n", 1))
    got = intent_edit.commit("Lab", "r2", text.replace("\nusers:\n", "\nusers:\n" + account, 1),
                             "the blind runs' temporary lab account", opened["base"],
                             "operator@example.com")
    assert got["ok"], got
    card = "document.querySelector('#intent-secrets')"
    store = ("['f-sr-value', 'f-sr-again'].forEach(function (i) { "
             "document.getElementById(i).value = 'Shot-Not-Real-1'; }); "
             "document.getElementById('f-sr-why').value = "
             "'Blind runs: the temporary lab account (C2193)'; "
             "document.querySelector('#sr-form button[data-op=\"set-secret-value\"]').click()")
    states = [
        ("view", f"{card}.scrollIntoView()", f"!!{card}"),
        ("open", "document.querySelector('#intent-secrets a[data-op=\"set-secret-value\"]"
                 "[href*=\"user_lab_secret\"]').click()", "!!document.querySelector('#sr-form')"),
        ("done", store, "!!document.querySelector('#intent-secrets [data-sr-done]')"),
    ]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("tab-intent-secrets", served, "/v2/device/r2?tab=intent", states,
                boards=(("DevIntentSecrets.dc.html", 1440),))


def test_planned_restart(monkeypatch, tmp_path):
    """Board planned-restart (C1361; docs/boards/planned-restart.html, 1180) beside r2's
    Declare a planned restart… card on the browser layout test's lab: the card as the More
    menu opens it, the window declared with a reason (the answer in the card, End the window
    now under it), then ended with a reason."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    # The windows in the test's own folder (C1864), never the session's store.
    monkeypatch.setattr("modules.restarts._data", lambda name: str(tmp_path / name))
    declare = ("document.getElementById('pr-why').value = 'power supply swap'; "
               "document.querySelector('form[hx-post*=\"/planned-restarts/declared\"] button[type=submit]')"
               ".click()")
    end = ("document.getElementById('pr-end-why').value = 'the swap is done'; "
           "document.querySelector('form.pr-end button[type=submit]').click()")
    states = [
        ("card", None, "!!document.querySelector('#device-op #pr-why')"),
        ("declared", declare, "!!document.querySelector('#planned-restart-result .notice-ok')"),
        ("ended", end, "/Ended at/.test(document.querySelector('#planned-restart-result')"
                       ".textContent)"),
    ]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("planned-restart", served, "/v2/device/r2?op=planned_restart", states,
                boards=(("planned-restart.html", 1280),),
                widths=((1280, 1.0), (390, 2.0)))


def test_device_more(monkeypatch, tmp_path):
    """Board device-more (C3717; docs/boards/device-more.html, 1180) beside r2's More menu
    on the browser layout test's lab, opened: its items in groups, each headed by the question
    it answers, Retire alone at the foot, at 1280 and 390 (a hover's words are no picture:
    tests/test_actions_menu_groups.py reads them)."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    wrap = "document.querySelector('[data-op=persist]').closest('.menu-wrap')"
    states = [
        ("open", wrap + ".querySelector('button[aria-haspopup=menu]').click()",
         "getComputedStyle(" + wrap + ".querySelector('.menu')).display != 'none'"),
    ]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("device-more", served, "/v2/device/r2", states,
                boards=(("device-more.html", 1280),),
                widths=((1280, 1.0), (390, 2.0)))


def test_tab_intent_layers(monkeypatch, tmp_path):
    """Board FC's FC3 (`FleetChanges.dc.html`, 1440; approved with changes 2026-11-01, C2283)
    beside r2's Intent tab on the browser layout test's lab, given two committed layers it
    takes, as `layers/` files are committed: the network layer's domain name, which r2's own
    overrides, and the tag blind-lab layer's account `lab`, r2's row carrying the tag."""
    import subprocess

    import yaml

    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.nsot.profile._row_of",
                        lambda list_name, host: dict(L.R2, _tags=["blind-lab"]))
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    for name, doc, why in (
            ("network.yml", {"domain_name": "corp.example"}, "network: the domain"),
            ("tag-blind-lab.yml", {"users": [{"name": "lab", "privilege": 15,
                                              "secret_kind": "secret",
                                              "secret_ref": "user_lab_secret"}]},
             "tag blind-lab: the temporary lab account")):
        os.makedirs(os.path.join(lab["repo"], "layers"), exist_ok=True)
        with open(os.path.join(lab["repo"], "layers", name), "w", encoding="utf-8") as fh:
            fh.write(yaml.safe_dump(doc))
        for args in (("add", "--", f"layers/{name}"), ("commit", "-q", "-m", why)):
            subprocess.run(["git", "-C", lab["repo"], *args], check=True, env=env,
                           capture_output=True)
    table = "document.querySelector('[data-intent-layers]')"
    states = [("view", f"{table}.scrollIntoView()", f"!!{table}")]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("tab-intent-layers", served, "/v2/device/r2?tab=intent", states,
                boards=(("FleetChanges.dc.html", 1440),))


def test_intent_layers(monkeypatch, tmp_path):
    """Board FC's FC2 (`FleetChanges.dc.html`, 1440; approved with changes 2026-11-01, C2283)
    beside Source of Truth › Intent on the browser layout test's lab (r2 and r6), given the
    board's layers committed as `layers/` files are: the network's domain, which r2 overrides,
    and tag blind-lab's account `lab` on r2; tag blind-lab chosen, as the board draws it."""
    import subprocess

    import yaml

    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [
        dict(L.R2, _tags=["blind-lab"], _site="lab-a"), dict(L.R6, _site="lab-a")])
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    for name, doc, why in (
            ("network.yml", {"domain_name": "corp.example", "ntp_servers": ["192.0.2.123"]},
             "network: the domain and the NTP server"),
            ("site-lab-a.yml", {"snmp": {"settings": ["location lab-a"]}},
             "site lab-a: its location"),
            ("tag-blind-lab.yml", {"users": [{"name": "lab", "privilege": 15,
                                              "secret_kind": "secret",
                                              "secret_ref": "user_lab_secret"}]},
             "tag blind-lab: the temporary lab account")):
        os.makedirs(os.path.join(lab["repo"], "layers"), exist_ok=True)
        with open(os.path.join(lab["repo"], "layers", name), "w", encoding="utf-8") as fh:
            fh.write(yaml.safe_dump(doc))
        for args in (("add", "--", f"layers/{name}"), ("commit", "-q", "-m", why)):
            subprocess.run(["git", "-C", lab["repo"], *args], check=True, env=env,
                           capture_output=True)
    states = [("view", "window.scrollTo(0, 0)", "!!document.querySelector('[data-chosen]')")]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("intent-layers", served, "/v2/intent?list=Lab&layer=tag-blind-lab", states,
                boards=(("FleetChanges.dc.html", 1440),))


def test_fleet_plan(monkeypatch, tmp_path):
    """Board FC's FC4 (`FleetChanges.dc.html`, 1440; approved with changes 2026-11-01, C2283)
    beside a layer change's plan on Source of Truth › Intent, on the browser layout test's lab:
    r2's own NTP server taken out (committed), r2's row tagged blind-lab, and tag blind-lab given
    an NTP server through the form, planned as a person does: the form filled, Plan the change,
    then the plan."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [
        dict(L.R2, _tags=["blind-lab"]), dict(L.R6)])
    from modules.nsot import hostvars
    from modules.nsot.repo import save_host_vars
    intent = hostvars.read_committed(lab["repo"], "r2")
    intent["ntp_servers"] = []
    hostvars.write_committed(lab["repo"], intent)
    assert save_host_vars("Lab", ["r2"], actor="t", source="extraction")["ok"]
    # THE apply recorded (FC5's shot): r2 deployed and verified, nothing reaches a device.
    from modules.nsot.deploy import DEPLOYED
    monkeypatch.setattr("routes.deploy.apply_batch", lambda ln, conf, hashes, **kw: {
        "results": [{"device": d, "outcome": DEPLOYED, "verify": {"ok": True}} for d in conf]})
    card = "document.querySelector('#fc-plan')"
    # Each width's run commits the layer, so the next width plans from what it holds.
    held = {1440: ("(absent)", "[192.0.2.123]"), 1280: ("[192.0.2.123]", "[192.0.2.124]"),
            390: ("[192.0.2.124]", "[192.0.2.125]")}
    approve = ("document.getElementById('fc-summary').value = 'Lab NTP server'; "
               "document.getElementById('fc-reason').value = 'the lab time source'; "
               "document.querySelector('#fc-plan form button[data-op=\"fleet-change\"]').click()")

    def states(width):
        before, after = held[width]
        fill = ("document.getElementById('fc-path-1').value = 'ntp_servers'; "
                f"document.getElementById('fc-before-1').value = '{before}'; "
                f"document.getElementById('fc-after-1').value = '{after}'; "
                "document.querySelector('#fc-plan button[data-op=\"fleet-change\"]').click()")
        return [("form", f"{card}.scrollIntoView()", f"!!{card}"),
                ("plan", fill, "!!document.querySelector('[data-fc-headline]')"),
                ("run", approve, "!!document.querySelector('[data-fc-done]')")]

    import app as A
    with browser.Served(A.app) as served:
        _d_walk("fleet-plan", served, "/v2/intent/change?list=Lab&layer=tag-blind-lab", states,
                boards=(("FleetChanges.dc.html", 1440),))


def test_tab_intent_words(tmp_path, monkeypatch):
    """Feature 7 (PHASE8_PLAN 15.16): board F7 (`IntentWords.dc.html`, 1440) beside s1's Intent
    tab on the host's real committed lab (tests/test_committed_before_p1's `host`): the row
    drawn, then a sentence drafted (hosted AI allowed, the adapter answering as planted) and
    previewed by the intent editor in place."""
    import json as _json
    from tests import browser
    from tests import test_ai_intent_change as F
    from tests import test_committed_before_p1 as P

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    host = P.host.__wrapped__(monkeypatch, tmp_path)
    world = F.world.__wrapped__(host, monkeypatch, tmp_path)
    world.answer = F.DESCRIBE
    row = "document.getElementById('intent-words')"

    def words(text):
        return ("var i = document.getElementById('iw-words'); i.value = " + _json.dumps(text)
                + "; i.form.querySelector('button[type=submit]').click()")

    def drafted(b):
        world.answer = F.DESCRIBE
        b.js(words("describe Gi0/1 as uplink to edge1") + "; return 1")

    def choose(width):
        def step(b):
            # Part 1's question answered: the first candidate (GigabitEthernet1/0), drafted;
            # each width its own words, as the width before committed its own. The walk's
            # quoted 'walk F7 test' reaches the model as <<text_1>> (prompt v2), so its
            # answer carries the placeholder, and the draft shows "walk F7 test <width>".
            world.answer = F._answer(("s1", [F._op("set_description",
                                                   interface="GigabitEthernet1/0",
                                                   description=f"<<text_1>> {width}")]))
            b.js("document.querySelector('.iw-pick .iw-choice').click(); return 1")
        return step

    def said(words_):
        return f"/{words_}/.test({row}.textContent)"

    _d_walk("tab-intent-words", None, "", [], boards=(
        ("IntentWords.dc.html", 1440),), widths=((1440, 1.0),))
    with browser.Served(host["app"]) as served:
        _d_walk("tab-intent-words", served, "/v2/device/s1?tab=intent&list=Lab", lambda w: [
            ("row", None, f"!!{row}"),
            ("drafted", drafted, said("How your words were read")),
            ("unknown", words("shut Gi9/9"), said("has no interface Gi9\\/9")),
            ("choose", words(F.WALK), said("which one\\?")),
            ("picked", choose(w), said("Commit this draft")),
            ("committed", "document.querySelector('.iw-commit button[type=submit]').click()",
             said("Committed to s1's intent"))],
            widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    assert _json.dumps(world.sent[0]["body"]).count("uplink to edge1") >= 1


def test_tab_history(tmp_path, monkeypatch):
    """C650 group D, tab:history: board D (`HistoryTimeline.dc.html`, 1280; signed off
    2026-10-03, "a device tab is the same timeline filtered to the device") beside r3's
    History tab, r3's real records (`_d_history_lab`), its rows closed and the newest
    opened."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = _d_history_lab(tmp_path, monkeypatch)
    try:
        import app as A
        with browser.Served(A.app) as served:
            _d_walk("tab-history", served, "/v2/device/r3?tab=history", [
                ("rows", None, _D_ROWS), ("open", _D_OPEN, _D_ROWS)],
                boards=(("HistoryTimeline.dc.html", 1280),),
                widths=((1280, 1.0), (1440, 1.0), (390, 2.0)))
    finally:
        next(gen, None)


def test_history(tmp_path, monkeypatch):
    """C650 group D, history.html: boards D (`HistoryTimeline.dc.html`, 1280), the earlier
    History board (`History.dc.html`, 1280) and 7.5's identity line
    (`HistoryIdentity.dc.html`, 1440) beside History: the same real records as r3's tab
    (`_d_history_lab`); then the browser layout test's widest timeline
    (tests/test_v2_layout_in_a_browser's `_timeline`: a denied decision, a nine-device
    golden marked known wrong, the identity line counting 52 commits), a row opened, the
    identity filter on, and the Baselines tab on its `BASELINES`."""
    from tests import browser
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = _d_history_lab(tmp_path, monkeypatch)
    try:
        import app as A
        with browser.Served(A.app) as served:
            _d_walk("history-real", served, "/v2/history?since=", [("rows", None, _D_ROWS)],
                    widths=((1280, 1.0),))
            from modules import reader_job
            from routes import v2
            monkeypatch.setattr(v2, "_history_timeline", L._timeline)
            real = reader_job.read_cached
            monkeypatch.setattr(reader_job, "read_cached", lambda name: (
                L.BASELINES if name == "baseline-usability" else real(name)))
            _d_walk("history", served, "/v2/history", [
                ("rows", None, _D_ROWS), ("open", _D_OPEN, _D_ROWS)],
                boards=(("HistoryTimeline.dc.html", 1280), ("History.dc.html", 1280),
                        ("HistoryIdentity.dc.html", 1440)),
                widths=((1280, 1.0), (1440, 1.0), (390, 2.0)))
            _d_walk("history-unverified", served, "/v2/history?identity=unverified",
                    [("rows", None, _D_ROWS)], widths=((1440, 1.0),))
            _d_walk("history-kinds", served, "/v2/history", [(
                "menu", "document.querySelector('details.hist-kinds').open = true",
                "!!document.querySelector('details.hist-kinds[open]')")],
                widths=((1280, 1.0),))
            _d_walk("history-baselines", served, "/v2/history?tab=baselines", [
                ("rows", None, "!!document.querySelector('.hist-bl details')")],
                widths=((1280, 1.0), (390, 2.0)))
    finally:
        next(gen, None)


def test_history_ai_call(tmp_path, monkeypatch):
    """15.14 (the operator, 2026-10-26): an AI call's row on History, opened, and "Show the
    prompt and the answer" pressed, the window drawn as a commit's "Show the change" is. No
    board draws an AI call (the kind is later than board D). Fed by tests/test_ai_explain's
    world (the real builder's pack, Explain's real request, a planted answer, recorded by the
    gateway), its fixtures chained by hand: this module's `lab` is test_save_v2's."""
    from tests import browser
    from tests import test_ai_explain as X
    from tests import test_device_v2 as DV
    from tests import test_evidence_pack as EP

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen = DV.lab.__wrapped__(tmp_path, monkeypatch)
    packs = EP.pack_lab.__wrapped__(next(gen), tmp_path, monkeypatch)
    w = X.world.__wrapped__(next(packs), monkeypatch, tmp_path)
    w.answer = X._answer(w.pack)
    assert X._explain(w)["ok"] is True
    row = "document.querySelector('.hist-tl details.tl-row[data-kind=\"ai_call\"]')"
    try:
        import app as A
        with browser.Served(A.app) as served:
            _d_walk("history-ai-call", served, "/v2/history?kind=ai_calls&since=", [
                ("rows", None, f"!!{row}"),
                ("open", f"{row}.open = true; {row}.querySelector('[id^=\"ai-\"] button').click()",
                 f"!!{row}.querySelector('.hist-ai')")],
                widths=((1280, 1.0), (390, 2.0)))
            # The device's History tab: the same rows, the calls whose subject names it.
            _d_walk("tab-history-ai-call", served, "/v2/device/r1?tab=history", [
                ("open", f"{row}.open = true; {row}.querySelector('[id^=\"ai-\"] button').click()",
                 f"!!{row} && !!{row}.querySelector('.hist-ai')")],
                widths=((1280, 1.0),))
    finally:
        next(packs, None)
        next(gen, None)


# --- C650 group E2: credentials ---

_E2_SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _e2_walk(name, served, states, widths, boards=()):
    """Group E2's walk: at each width, each board whose own width it is (*boards*: (file,
    width)), then each state in turn (label, the page's address or "" to stay, a step run on
    the page (JS text, or a callable given the browser) or None, a JS condition that says the
    state is drawn, the widths it is shot at or () for all), each shot as
    `<name>-<label>-page-<width>.png`."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as bs:
        for width, scale in widths:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                for board, at in boards:
                    if at == width:
                        b.go(bs.url(board))
                        _full(b, os.path.join(OUT, f"{name}-board-{board[:-8]}-{width}.png"))
                for label, url, step, drawn, only in states:
                    if only and width not in only:
                        continue
                    if url:
                        b.go(served.url(url))
                        b.wait_for(f"return !!window.htmx && !!window.Alpine && {_E2_SETTLED}",
                                   20)
                    if callable(step):
                        step(b)
                    elif step:
                        b.js(step + "; return 1")
                    b.wait_for(f"return ({drawn or 'true'}) && {_E2_SETTLED}", 30)
                    # A click scrolls the page; the full shot is taken from the top, so the
                    # sticky sidebar and bar are drawn where they stand at rest.
                    b.js("window.scrollTo(0, 0); return 1")
                    time.sleep(0.3)
                    if width < 480:
                        b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                             f"document.body.style.maxWidth = '{width}px'; return 1")
                    _full(b, os.path.join(OUT, f"{name}-{label}-page-{width}.png"))
                    if width < 480 and url:
                        png = b._call("GET", f"/session/{b.session}/screenshot")
                        with open(os.path.join(OUT, f"{name}-{label}-page-{width}-first.png"),
                                  "wb") as fh:
                            fh.write(base64.b64decode(png))


def test_credentials(tmp_path, monkeypatch, capsys):
    """Credentials › The emergency access backup beside board 7 (`DevBreakglassExport.dc.html`) and
    board 20 (`BreakglassRestore.dc.html`), on test_breakglass_export's lab (a real key, r1 and
    s1's credentials, the real export, check, drill and record format; its fixture's lines
    inline, Save's `lab` holding the name): a real export drilled by the CLI's own `drill` and
    recorded, its download intact, then r1 rotated and job health judging the record stale
    (the board's "not current"). The page; the export opened (A); the kept file checked (C,
    posted as the form posts it); and the export's result (B, the browser's word posted)."""
    import base64 as _b64

    from tests import browser
    from tests.test_breakglass_export import DEVICES, LIST, PASS
    from tests.test_credentials_v2 import TestTheOfflineDrill

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from cryptography.fernet import Fernet

    import app as A
    from modules import breakglass_export as BE
    from modules import reader_job

    key = Fernet.generate_key()
    (tmp_path / "key.key").write_bytes(key)
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.config.KEY_FILE", str(tmp_path / "key.key"))
    monkeypatch.setattr(BE, "list_devices", lambda ln: [dict(d) for d in DEVICES])
    token = Fernet(key).encrypt(b"a stored value").decode()
    monkeypatch.setattr(BE, "live_stores",
                        lambda data_dir="": {"credential_profiles.json": [token]})
    lab_ = {"client": A.app.test_client(), "dir": tmp_path, "key": key}
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == LIST)
    folder = tmp_path / "lists" / "lab"
    folder.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(folder))
    kept = tmp_path / "kept"
    kept.mkdir()
    line, d = TestTheOfflineDrill()._receipt(lab_, kept, capsys, monkeypatch)
    assert "Not recorded" not in lab_["client"].post(
        "/v2/credentials/drill", data={"list": LIST, "receipt": line}).get_data(as_text=True)
    intact = {"list": LIST, "sha256": d["sha256"], "browser_sha256": d["sha256"],
              "filename": d["filename"]}
    assert "Downloaded intact" in lab_["client"].post(
        "/v2/credentials/intact", data=intact).get_data(as_text=True)
    # r1 rotated since, and job health's read after the export judging the record stale.
    rotated = [dict(x) for x in DEVICES]
    rotated[0]["password"] = "R1-Rotated-Value-55"
    monkeypatch.setattr(BE, "list_devices", lambda ln: [dict(x) for x in rotated])
    judged = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(time.time()) + 1))
    stale = {"state": "ok", "doc": {"last_good": {"value_at": judged, "value": {"health": {
        "jobs": [{"unit": f"breakglass:{LIST}/r1", "device": "r1",
                  "state": "breakglass_stale"}]}}}}}
    real = reader_job.read_cached
    monkeypatch.setattr(reader_job, "read_cached",
                        lambda name, *a, **k: stale if name == "job-health"
                        else real(name, *a, **k))
    time.sleep(2)
    page = f"/v2/credentials?list={LIST}"
    check = (
        "var bin = atob(arguments[0]), a = new Uint8Array(bin.length);"
        "for (var i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i);"
        "var f = new FormData(); f.append('list', arguments[1]);"
        "f.append('passphrase', arguments[2]);"
        "f.append('file', new Blob([a]), arguments[3]);"
        "fetch('/v2/credentials/check', {method: 'POST', body: f, "
        "headers: {'HX-Request': 'true'}})"
        ".then(function (r) { return r.text(); }).then(function (t) {"
        "document.getElementById('bg-op').innerHTML = t; htmx.process("
        "document.getElementById('bg-op')); })")

    def checked(b):
        b.js(check + "; return 1", _b64.b64encode(_b64.b64decode(d["file"])).decode(), LIST,
             PASS, d["filename"])

    done = ("htmx.ajax('POST', '/v2/credentials/intact', {target: '#bg-op', swap: 'innerHTML', "
            f"values: {json.dumps(intact)}}})")
    with browser.Served(A.app) as served:
        _e2_walk("credentials", served, [
            ("record", page, None, "!!document.querySelector('#bg-record') && "
                                   "!!document.querySelector('#bg-drill')", ()),
            ("export", page + "&open=export", None,
             "!!document.querySelector('#bg-export [data-bg-pass]')", (1440, 390)),
            ("check", page, checked, "!!document.querySelector('#bg-op .bg-verdict')",
             (1440, 390)),
            ("done", page, done, "/Downloaded intact/.test((document.querySelector("
                                 "'#bg-op #bg-export') || {}).textContent || '')",
             (1440, 390)),
        ], widths=((1440, 1.0), (1280, 1.0), (390, 2.0)),
            boards=(("DevBreakglassExport.dc.html", 1440), ("BreakglassRestore.dc.html", 1440)))


# --- C650 group F1: landing ---

_F1_SETTLED = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"


def _f1_walk(served, name, path, widths, boards=(), states=(("", "", "true"),), dark=False):
    """Group F1's walk: at each width each board shot, then the page at *path* (in the dark
    theme when *dark*, chosen as the theme menu keeps it) and, in turn, each state of
    *states* (label, a script run on the page or "", a condition that says it is drawn),
    shot as `<name>[-<label>]-page-<width>.png`; a phone's page held to its column."""
    from tests.browser import Browser

    os.makedirs(OUT, exist_ok=True)
    with _Boards() as bs:
        for width, scale in widths:
            prefs = {"layout.css.devPixelsPerPx": str(scale)} if scale != 1.0 else {}
            with Browser(prefs=prefs) as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": width, "height": 1000})
                for board in boards:
                    b.go(bs.url(board))
                    _full(b, os.path.join(OUT, f"{name}-board-{board.split('/')[-1][:-8]}-"
                                               f"{width}.png"))
                b.go(served.url(path))
                if dark:
                    b.js("try { localStorage.setItem('nmas.theme', 'dark'); } catch (e) {} "
                         "return 1")
                    b.go(served.url(path))
                b.wait_for("return !!window.Alpine && " + _F1_SETTLED, 20)
                if width < 480:
                    b.js(f"document.documentElement.style.maxWidth = '{width}px'; "
                         f"document.body.style.maxWidth = '{width}px'; return 1")
                for label, step, drawn in states:
                    if step:
                        b.js(step + "; return 1")
                    b.wait_for(f"return ({drawn}) && {_F1_SETTLED}", 20)
                    time.sleep(0.4)
                    shot = f"{name}-{label}" if label else name
                    _full(b, os.path.join(OUT, f"{shot}-page-{width}.png"))
                    if width < 480:
                        png = b._call("GET", f"/session/{b.session}/screenshot")
                        with open(os.path.join(OUT, f"{shot}-page-{width}-first.png"),
                                  "wb") as fh:
                            fh.write(base64.b64decode(png))


def test_landing(tmp_path, monkeypatch):
    """Needs attention (NSOT_GUI_BRIEF 13) beside `redesign/Main.dc.html` (1440),
    `redesign/LandingPhone.dc.html` and `redesign/NavPhone.dc.html` (390), `BrandSidebar`,
    `KnownNoise` and `C566Coverage` (1440). On the browser layout test's lab (tests/
    test_profile_apply's: r2's real configuration and intent), with the management section
    proposed and `_common.j2` committed as the shipped version from before P1 (tests/
    test_template_bring's stale lab, so C566's row is raised by the real source), and every
    other source as the payload check's provider builds it (`payload_providers.
    needs_attention`: job health over the measured systemd shapes, a real drift run, an
    approval, an overdue onboarding, a rollback block, a failed deploy, a denied baseline, an
    authorisation, an unreadable source). Two receipts written through the real store."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    # What was checked left Home for Settings › System health (the UX fork's step 5a, C4452):
    # its opened state is shot there (test_system_health).
    drawer = ("document.querySelector('.menu-btn').click()",
              "!!document.querySelector('.sidebar.open')")
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "landing", "/v2/", ((1440, 1.0), (1280, 1.0)),
                 boards=("redesign/Main.dc.html",))
        _f1_walk(served, "landing-brand", "/v2/", ((1440, 1.0),),
                 boards=("BrandSidebar.dc.html", "KnownNoise.dc.html", "C566Coverage.dc.html"))
        _f1_walk(served, "landing-dark", "/v2/", ((1440, 1.0),), dark=True)
        _f1_walk(served, "landing-phone", "/v2/", ((390, 2.0),),
                 boards=("redesign/LandingPhone.dc.html", "redesign/NavPhone.dc.html"),
                 states=(("", "", "true"), ("drawer",) + drawer))


def test_landing_nar(tmp_path, monkeypatch):
    """Board NA-R (`AttentionRedesign.dc.html`, 1440; PHASE8_PLAN 20.6) beside Needs attention
    in the landing walk's world: as it opens (Critical open, each item one line), with its
    first critical item opened (What to do, then Details), and at phone width."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    opened = ("document.querySelector('#attention details.att').open = true",
              "document.querySelector('#attention details.att').open")
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "nar", "/v2/", ((1440, 1.0), (1280, 1.0)),
                 boards=("AttentionRedesign.dc.html",),
                 states=(("", "", "true"), ("opened",) + opened))
        _f1_walk(served, "nar-phone", "/v2/", ((390, 2.0),),
                 states=(("", "", "true"), ("opened",) + opened))


from tests.test_attention_names_networks import store, two  # noqa: E402,F401 (its two networks)


def test_attention_other_networks(two, monkeypatch):  # noqa: F811
    """C2335: Needs attention on Default with items on Branch too (two real networks,
    tests/test_attention_names_networks.py's): Branch's items are one line above Default's
    list; and Default with none of its own. Its Open, pressed, asks for Branch's own list. No
    board draws it: the operator's words do."""
    from modules import attention, attention_store
    from tests import browser
    from tests.test_attention_names_networks import _about, _coverage_rows, _source

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    jobs = _coverage_rows()
    away = _source(_about("Branch", "one"), _about("Branch", "two", "danger"))
    import app as A_
    with browser.Served(A_.app) as served:
        monkeypatch.setattr(attention, "SOURCES", (
            away, lambda: attention.job_health_source(health=lambda: {"jobs": jobs})))
        _f1_walk(served, "attention-elsewhere", "/v2/?list=Default", ((1280, 1.0),))
        _f1_walk(served, "attention-elsewhere-dark", "/v2/?list=Default", ((1280, 1.0),),
                 dark=True)
        _f1_walk(served, "attention-elsewhere-phone", "/v2/?list=Default", ((390, 2.0),))
        monkeypatch.setattr(attention, "SOURCES", (away,))
        _f1_walk(served, "attention-elsewhere-alone", "/v2/?list=Default", ((1280, 1.0),))
        asked, real = [], attention_store._live
        monkeypatch.setattr(attention_store, "_live",
                            lambda network: (asked.append(network), real(network))[1])
        with browser.Browser() as b:
            b.go(served.url("/v2/?list=Default"))
            assert set(asked) == {"Default"}
            b.click('[data-elsewhere="Branch"] a')
            b.wait_for("return location.search === '?list=Branch'"
                       " && !!document.querySelector('[data-attention-row^=\"alike:sdn_loop\"]')", 15)
            assert "Branch" in asked


def test_system_health(tmp_path, monkeypatch):
    """The UX fork's step 5a (C4452): board system-health (docs/boards/system-health.html,
    copied into NMAS_BOARDS_DIR; artboards A to C) beside Home and Settings › System health in
    the landing walk's world, whose job health raises a row per reader that never ran and whose
    planted source cannot be read: all Mercury's own, so Home draws the one line and System
    health the items, the readers one group, opened in a second state."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    # The group opened as a person opens it: a click on its summary.
    group = "#attention details[data-attention-row^=\"alike:\"]"
    opened = (f"document.querySelector('{group} > summary').click()",
              f"document.querySelector('{group}').open")
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "system-health-home", "/v2/", ((1280, 1.0),),
                 boards=("system-health.html",))
        _f1_walk(served, "system-health", "/v2/system-health", ((1280, 1.0),),
                 states=(("", "", "true"), ("opened",) + opened))
        _f1_walk(served, "system-health-dark", "/v2/system-health", ((1280, 1.0),), dark=True)
        _f1_walk(served, "system-health-phone", "/v2/system-health", ((390, 2.0),))


def test_recently_cleared(tmp_path, monkeypatch):
    """C1319 (Core 1.0's K27): board recently-cleared (docs/boards/recently-cleared.html,
    copied into NMAS_BOARDS_DIR; artboards A to D) beside Recently cleared in the landing walk's
    world, over Needs attention's record as tests/test_attention_cleared.py plants it (five
    sightings: resolved, turned critical, acknowledged, by time, one still open): at 1280, a
    moment answered, dark, and at 390."""
    from tests import browser
    from tests.test_attention_cleared import _local, plant

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    t0 = plant()
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "recently-cleared", "/v2/attention/cleared", ((1280, 1.0),),
                 boards=("recently-cleared.html",))
        _f1_walk(served, "recently-cleared-at", f"/v2/attention/cleared?at={_local(t0 + 180)}",
                 ((1280, 1.0),))
        _f1_walk(served, "recently-cleared-dark", "/v2/attention/cleared", ((1280, 1.0),),
                 dark=True)
        _f1_walk(served, "recently-cleared-phone", "/v2/attention/cleared", ((390, 2.0),))


def test_home_tiles(tmp_path, monkeypatch):
    """The UX fork's step 5b (C4452): board home-tiles (docs/boards/home-tiles.html, copied into
    NMAS_BOARDS_DIR; artboards A to C) beside Home in the landing walk's world, at 1280, dark,
    and at phone width with the drawer opened."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    drawer = ("document.querySelector('.menu-btn').click()",
              "!!document.querySelector('.sidebar.open')")
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "home-tiles", "/v2/", ((1280, 1.0),), boards=("home-tiles.html",))
        _f1_walk(served, "home-tiles-dark", "/v2/", ((1280, 1.0),), dark=True)
        _f1_walk(served, "home-tiles-phone", "/v2/", ((390, 2.0),),
                 states=(("", "", "true"), ("drawer",) + drawer))


def test_home_strip_and_recent_changes(tmp_path, monkeypatch):
    """The UX fork's steps 5c and 5d (C4452): boards recent-changes and availability-strip
    (copied into NMAS_BOARDS_DIR) beside Home in the landing walk's world, with a rollback and
    a failure among its receipts and five devices' last 24 hours held by the reachability
    reader, at 1280, dark, and at phone width."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    from modules import device_page
    from modules.nsot import receipts

    now = time.time()
    iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - s))  # noqa: E731
    assert receipts.write("Lab", [
        {"id": "s5a", "at": iso(7200), "action": "deploy", "device": "r3",
         "actor": "operator@example.com", "outcome": "failed", "program_lines": 4,
         "reason": "OSPF lost its neighbour", "golden_commit": "",
         "rollback": {"performed": True, "state": "restored"}},
        {"id": "s5b", "at": iso(300), "action": "deploy", "device": "r9",
         "actor": "operator@example.com", "outcome": "deployed", "program_lines": 3,
         "reason": "", "golden_commit": "abc1234def", "matches_confirmed": True,
         "checks": {"ran": True, "ok": True}}])["ok"]
    shape = {"o": "720", "m": "720.2.0", "d": "720.40.37", "n": "0"}

    def ring(cells):
        """The reader's ring (`reachability.ring`), oldest hour first."""
        return {"hour": int(now // 3600) * 3600, "cells": " ".join(shape[c] for c in cells)}
    devices = {ip: {"address": ip, "hostname": host, "list": "Lab", "answering": True,
                    "since": iso(3600), "hours": ring(cells)}
               for ip, host, cells in (
                   ("192.0.2.2", "r2", "o" * 14 + "dm" + "o" * 8),
                   ("2001:db8::3", "r3", "o" * 20 + "m" + "o" * 3),
                   ("192.0.2.6", "r6", "o" * 24),
                   ("192.0.2.9", "r9", "n" * 6 + "o" * 18),
                   ("192.0.2.10", "r10", "o" * 24))}
    real = device_page._cached
    monkeypatch.setattr(device_page, "_cached", lambda reader, list_name="": (
        ({"devices": devices}, iso(20), "") if reader == "reachability"
        else real(reader, list_name)))
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "home-strip", "/v2/", ((1280, 1.0),),
                 boards=("availability-strip.html", "recent-changes.html"))
        _f1_walk(served, "home-strip-dark", "/v2/", ((1280, 1.0),), dark=True)
        _f1_walk(served, "home-strip-phone", "/v2/", ((390, 2.0),),
                 states=(("", "", "true"),
                         ("drawer", "document.querySelector('.menu-btn').click()",
                          "!!document.querySelector('.sidebar.open')")))


def test_setup_checklist(tmp_path, monkeypatch):
    """The UX fork's step 6 (C4452): board setup-checklist (copied into NMAS_BOARDS_DIR) beside
    Home in the landing walk's world with its network's sources read as a fresh network's (no
    profile, no device, no saved config, no monitoring), at 1280, dark, and at phone width with
    the drawer; and Devices with no device."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _landing_world(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.credentials.list_profiles", lambda: [])
    monkeypatch.setattr("modules.setup_checklist._devices", lambda network: (
        False, "its devices file lists no device, and it has no repository yet"))
    monkeypatch.setattr("modules.setup_checklist._saved", lambda network: (
        False, "no saved config yet"))
    monkeypatch.setattr("modules.setup_checklist._monitoring", lambda network: (
        False, "neither Prometheus nor Grafana set"))
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "setup-checklist", "/v2/", ((1280, 1.0),),
                 boards=("setup-checklist.html",))
        _f1_walk(served, "setup-checklist-dark", "/v2/", ((1280, 1.0),), dark=True)
        _f1_walk(served, "setup-checklist-phone", "/v2/", ((390, 2.0),),
                 states=(("", "", "true"),
                         ("drawer", "document.querySelector('.menu-btn').click()",
                          "!!document.querySelector('.sidebar.open')")))


def _landing_world(tmp_path, monkeypatch):
    """The landing walk's lab and sources (test_landing's docstring), built once per test."""
    from tests import payload_providers as PP
    from tests import test_profile_apply as P
    from tests.test_profile_reaches_the_program import _propose_management
    from tests.test_template_bring import _commit_stale

    lab_ = P.lab.__wrapped__(monkeypatch, tmp_path)
    # The modules that bound the accessor when imported (test_device_v2's lab does the same).
    for bound in ("modules.device", "modules.inventory", "modules.inventory.source_config"):
        monkeypatch.setattr(f"{bound}.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    # The devices are Lab's, the network the page shows: the lists themselves say so, or every
    # row naming a device is another network's and leaves the page (C2335).
    monkeypatch.setattr("modules.device.get_device_lists", lambda: [
        {"name": "Lab", "filename": "lab", "device_count": 1, "is_current": True}])
    _propose_management(lab_)
    _commit_stale(lab_)
    PP.needs_attention(monkeypatch, tmp_path)
    from modules import attention as A
    from modules.nsot import listref, receipts

    monkeypatch.setattr(A, "SOURCES", tuple(A.SOURCES) + (
        lambda: A.template_behind_source(listref.resolve("Lab")),))
    now = time.time()
    iso = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - s))  # noqa: E731
    assert receipts.write("Lab", [
        {"id": "f1a", "at": iso(5400), "action": "deploy", "device": "r6",
         "actor": "operator@example.com", "outcome": "deployed", "program_lines": 4,
         "reason": "", "golden_commit": "abc1234def"},
        {"id": "f1b", "at": iso(600), "action": "restore", "device": "r2",
         "actor": "operator@example.com", "outcome": "refused", "program_lines": 0,
         "reason": "the device moved since the preview", "golden_commit": ""}])["ok"]


# --- C650 group F2: show_commands, show_commands_run ---

def _f2_reads_lab(tmp_path, monkeypatch):
    """Show commands' lab (tests/test_show_commands.py): test_device_v2's lab (r3, IOS-XE; r9,
    IOS), its fixture's body called here (this module's `lab` is Save's), the sessions faked at
    the connection seam answering from real captures, and board F's Loki stand-in (r3's line
    arrives, r9's never; `lp`). A command whose answer is an exception raises it, so a read
    fails as a device's would."""
    from tests import test_device_v2 as D
    from tests import test_show_commands as T

    gen = D.lab.__wrapped__(tmp_path, monkeypatch)
    built = next(gen)
    sc = T.sc.__wrapped__(built, monkeypatch)
    lp = T.lp.__wrapped__(sc, monkeypatch)

    def answer(conn, command, **kw):
        got = conn.answer(command)
        if isinstance(got, Exception):
            raise got
        return got
    monkeypatch.setattr("modules.commands.run_device_command", answer)
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    return gen, lp


def test_show_commands_pick(tmp_path, monkeypatch):
    """C548's board B (ReadsFleetPick, 1440) beside Show commands' pick card: three commands,
    the third refused across devices, two saved sets; board F's footer (ReadsLogPath, 1440) with
    Loki configured; board C582 (ReadsReasonC582, 1440): a send log at level 2 typed, then its
    reason given beside a second line that is not a test. Phone width without a board: board E
    and G draw only the device's Ask tab and the run's page."""
    from urllib.parse import urlencode

    from tests import browser
    from tests import test_show_commands as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen, sc = _f2_reads_lab(tmp_path, monkeypatch)
    try:
        from modules.nsot import command_sets
        for name, cmds, why in (
                ("Routing health", ["show ip ospf neighbor", "show ip route summary"],
                 "OSPF and the route table"),
                ("Time", ["show clock"], "")):
            assert command_sets.save("Lab", name, cmds, "operator@example.com", why)["ok"]
        pick = "/v2/show-commands?" + urlencode(
            {"list": "Lab", "command": ["show ip ospf neighbor", "show clock",
                                        "show tech-support"]}, doseq=True)
        asked = "/v2/show-commands?" + urlencode({"list": "Lab", "command": [T.URGENT]},
                                                doseq=True)
        given = "/v2/show-commands?" + urlencode(
            {"list": "Lab", "command": [T.URGENT, "send log 2 MERCURY alert rule check"],
             "reason": T.REASON}, doseq=True)
        import app as A
        with browser.Served(A.app) as served:
            _shoot("show-commands", "ReadsFleetPick.dc.html", lambda w: pick, served,
                   widths=((1440, 1.0), (1280, 1.0)))
            _shoot("show-commands", "", lambda w: pick, served, widths=((390, 2.0),))
            _shoot("show-commands-logpath", "ReadsLogPath.dc.html",
                   lambda w: "/v2/show-commands?list=Lab", served, widths=((1440, 1.0),))
            _shoot("show-commands-reason", "ReadsReasonC582.dc.html", lambda w: asked, served,
                   widths=((1440, 1.0), (390, 2.0)))
            _shoot("show-commands-reason-given", "", lambda w: given, served,
                   widths=((1440, 1.0),))
    finally:
        next(gen, None)


def test_show_commands_run(tmp_path, monkeypatch):
    """C548's boards C (ReadsFleetResult), C2 (ReadsResultC2), D (ReadsCompare) and F's result
    (ReadsLogPath), 1440, and E and G at 390 (ReadsPhone, ReadsLogPathPhone) beside a run's
    page, runs started through the real route on Show commands' lab: two commands answered
    alike and not; C2's OSPF captures (r9's IPv6 answer empty) as opened, with Dead Time
    ticked, and against r3; r3 and r9 side by side and only the differences; a run with r3's
    `show ip interface` failing (planted), its `show logging` past the cap (s1's capture
    repeated) and r9 held by another operation; and the logging-path test's result."""
    from tests import browser
    from tests import test_show_commands as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen, sc = _f2_reads_lab(tmp_path, monkeypatch)
    try:
        from modules.nsot import device_ops
        ans = sc["fleet"].answers
        ans["r3"]["show ip ospf neighbor"] = T.OSPF
        ans["r9"]["show ip ospf neighbor"] = T.OSPF_LATER
        ans["r3"]["show ipv6 ospf neighbor"] = T._cap("r3__show_ipv6_ospf_neighbor.txt")
        ans["r9"]["show ipv6 ospf neighbor"] = ""
        _r, plain = T._run(sc, ["show clock", "show ip interface"])
        _r, c2 = T._run(sc, ["show ip ospf neighbor", "show ipv6 ospf neighbor"])
        logging_ = T._cap("s1__show_logging__after_clear_logging.txt")
        ans["r3"]["show logging"] = logging_ * (40 * 1024 // len(logging_) + 1)
        ans["r3"]["show ip interface"] = TimeoutError("did not answer in 120 s")
        # r9 held: since C3832 a read runs beside the hold, so r9 answers and nothing is
        # skipped (C4501).
        with device_ops.hold("Lab", "r9", "deploy", "operator@example.com",
                             detail="a deploy, for this shot"):
            _r, failed = T._run(sc, ["show clock", "show ip interface", "show logging"])
        _r, logpath = T._test(sc)
        import app as A
        with browser.Served(A.app) as served:
            _shoot("show-commands-run", "ReadsFleetResult.dc.html", lambda w: plain, served,
                   widths=((1440, 1.0), (1280, 1.0)))
            _shoot("show-commands-run", "ReadsPhone.dc.html", lambda w: plain, served,
                   widths=((390, 2.0),))
            _shoot("show-commands-run-failed", "", lambda w: failed, served,
                   widths=((1440, 1.0),))
            _shoot("show-commands-run-c2", "ReadsResultC2.dc.html", lambda w: c2, served,
                   widths=((1440, 1.0), (1280, 1.0)))
            _shoot("show-commands-run-c2", "ReadsLogPathPhone.dc.html", lambda w: c2, served,
                   widths=((390, 2.0),))
            run_id = c2.split("/run/", 1)[1].split("?", 1)[0]
            r = sc["client"].post(f"/v2/show-commands/run/{run_id}/ignore?list=Lab",
                                  data={"command": "show ip ospf neighbor",
                                        "column": ["Dead Time"]},
                                  headers={"HX-Request": "true"})
            assert r.status_code == 200
            _shoot("show-commands-run-c2-ignored", "", lambda w: c2, served,
                   widths=((1440, 1.0),))
            _shoot("show-commands-run-c2-against", "",
                   lambda w: c2 + "&against=r3&show=differences", served, widths=((1440, 1.0),))
            _shoot("show-commands-run-compare", "ReadsCompare.dc.html",
                   lambda w: plain + "&left=r3&right=r9&command=show%20ip%20interface", served,
                   widths=((1440, 1.0), (390, 2.0)))
            _shoot("show-commands-run-logpath", "ReadsLogPath.dc.html", lambda w: logpath,
                   served, widths=((1440, 1.0),))
            _shoot("show-commands-run-logpath", "", lambda w: logpath, served,
                   widths=((390, 2.0),))
    finally:
        next(gen, None)


# --- C650: save, pending, retired (the screens the operator's walk W4 touched, 2026-10-17) ---

def _w4_press(b, css, until, timeout=60):
    """Press *css* as a person does (scrolled into view, clicked) and wait for *until*."""
    b.js("var e = document.querySelector(arguments[0]); e.scrollIntoView({block: 'center'}); "
         "e.click(); return 1", css)
    b.wait_for(f"return !!({until})", timeout)


def test_save_page(lab, monkeypatch):            # noqa: F811 (Save's lab, imported above)
    """Devices › Save (7.4's board C, `SaveAll.dc.html`, at 1440 and 1280) on Save's lab
    (tests/test_save_v2.py: r2's real capture as its golden, r3 answering and not in the
    manifest, r4 not answering, s9 with no driver; the hourly startup check read r2 not saved
    and r3 saved). The plan for all four; the result of r2 and r3 confirmed in the page as a
    person does (r2's running moved by `_broken`, so its golden is recorded; r3 refused by the
    manifest: a partial); then the whole network (r2 alone) saved, its baseline decided. The
    run between is the one stepper's, shot by `test_stepper` (docs/fidelity/stepper.md)."""
    from tests import browser
    from tests.test_intent_match import _broken
    from tests.test_save_v2 import _startup_check

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules.nsot import listref

    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    _startup_check(lab, [{"list": "Lab", "device": "r2", "state": "not_persisted",
                          "detail": "the startup config does not carry username nmas"},
                         {"list": "Lab", "device": "r3", "state": "persisted"}])
    widths = ((1440, 1.0), (1280, 1.0), (390, 2.0))
    _group_a_boards("save", "SaveAll.dc.html", ((1440, 1.0), (1280, 1.0)))
    card = "document.getElementById('save-op')"
    runs = {"n": 0}

    def save_two(b):
        # Each width's run records a golden: r2's running alternates, so it always moved.
        runs["n"] += 1
        lab["running"]["r2"] = _broken(lab["captured"]) if runs["n"] % 2 else lab["captured"]
        _w4_press(b, "#save-op .op-confirm",
                  f"{card} && {card}.textContent.indexOf('1 saved and recorded, 1 not') >= 0")

    def save_all(b):
        _w4_press(b, "#save-op .op-confirm",
                  f"{card} && /baseline earned|No baseline/.test({card}.textContent)")

    import app as A
    with browser.Served(A.app) as served:
        _group_a_page("save-plan", served,
                      "/v2/devices/save?list=Lab&device=r2&device=r3&device=r4&device=s9", widths)
        _group_a_page("save-result", served, "/v2/devices/save?list=Lab&device=r2&device=r3",
                      widths, act=save_two)
        lab["rows"][:] = lab["rows"][:1]                     # r2 is the whole network
        lab["running"]["r2"] = lab["captured"]               # at its committed intent
        _group_a_page("save-fleet", served, "/v2/devices/save?list=Lab&all=1",
                      ((1440, 1.0), (390, 2.0)), act=save_all)


def test_pending_page(tmp_path, monkeypatch):
    """A pending device's page (`pending.html`) beside the canvas's pending device page
    (`OnboardPanel.dc.html`, 1440 and 1280) and board M (`ZtpPlan.dc.html`, 1440), fed the rows
    the page's own tests build (tests/test_onboard_v2.py's `TestAPendingDevice.PENDING`,
    tests/test_onboarding_progress.py's ZTP row and probe answer): bp1 by ZTP, fetched and
    answering; bp1 static, overdue, its last Verify failed; Verify's preview (that test file's
    preview model) and its result stopped at the rotation (its stepper test's steps), each
    pressed in the page; Abandon's dry run, the real `abandon_onboarding` on
    tests/test_onboard_abandon.py's repository; the (i)'s help panel."""
    from tests import browser
    from tests import test_onboarding_progress as OPT
    from tests.test_onboard_abandon import _onboard
    from tests.test_onboard_abandon import repo as abandon_repo
    from tests.test_onboard_v2 import TestAPendingDevice as P

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import preview_confirm as PC
    from modules.nsot import onboard as O
    from modules.nsot.onboard import PHASE_TWO_STEPS
    from routes import onboard as RO

    # Abandon's dry run, from the real core on a real repository (its own monkeypatches undone
    # before the page is served).
    (tmp_path / "abandon").mkdir()
    with pytest.MonkeyPatch.context() as mp:
        repo = _device_fx(abandon_repo, tmp_path / "abandon", mp)
        _onboard(repo)
        mp.setattr("modules.netbox_client.remove_device_from_netbox",
                   lambda *a, **k: {"ok": True, "deleted": [], "skipped": [], "message": "dry"})
        dry = RO.abandon_run("bp1", {"list_name": "probe", "dry_run": "1"}, "")
    assert dry[0].get("steps"), dry
    monkeypatch.setattr(RO, "abandon_run", lambda name, data, actor, confirmed="": dry)
    pv = PC.build(action="verify", summary="Verify bp1: it answered.",
                  targets=[{"name": "bp1", "state": "ready", "selectable": True,
                            "select_data": {"fingerprint": "f" * 64},
                            "program": {"lines": ["no snmp-server community"]},
                            "operands": [{"name": "address", "value": "192.0.2.9"}],
                            "gates": [PC.gate("reached", "pass", "it answered")]}],
                  what_not=[], nothing_left_out="Nothing left out.",
                  confirm={"may": True, "statement": "You are confirming as x."})
    monkeypatch.setattr(RO, "verify_preview_of",
                        lambda name, data, req: ({"ok": True, "preview": pv}, 200))
    ran = [{"step": "verify", "ok": True, "detail": "answered"},
           {"step": "capture", "ok": True, "detail": ""},
           {"step": "rotate", "ok": False, "detail": "the new secret did not log in"}]
    ran += [{"step": s, "ok": False, "detail": "did not run"} for s in PHASE_TWO_STEPS[3:]]
    monkeypatch.setattr(RO, "verify_run", lambda name, data, ident: ({
        "ok": False, "steps": ran, "stopped_at": "rotate", "reason": "rotation refused",
        "result": {"level": "failed", "happened": {"summary": "bp1 is still pending"},
                   "did_not": {"items": []}}}, 200))

    def rows(row, stage=None, stored=None, runs=None):
        monkeypatch.setattr("modules.nsot.manifest.pending_devices", lambda repo: [dict(row)])
        # The onboarding-progress reader's read of it, its stage too (C3166: the page draws
        # that read, never Kea's on the request).
        OPT._stored(monkeypatch, OPT._held(row, stage, stored) if stage else stored)
        monkeypatch.setattr(O, "read_runs", lambda repo: runs or {
            "state": "ok", "error": "", "rows": []})

    actions = "document.getElementById('pending-actions')"
    verify_btn = '#pending-actions form[hx-post*="verify/preview"] button'
    confirm = '#pending-actions form[hx-post*="/verify"]:not([hx-post*="preview"]) button'

    settled = "!document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')"

    def verify(b):
        # Settled first: a confirm pressed before htmx has processed the card submits the
        # form as a page of its own.
        _w4_press(b, verify_btn, f"document.querySelector('{confirm}') && {settled}", 30)

    def verified(b):
        verify(b)
        _w4_press(b, confirm, f"{actions} && /still pending/.test({actions}.textContent) && "
                              f"{actions}.querySelector('[data-run-stepper]')", 30)

    def abandon(b):
        _w4_press(b, '#pending-actions form[hx-post*="abandon/preview"] button',
                  "document.querySelector('#pending-actions form[hx-post*=\"/abandon\"]"
                  ":not([hx-post*=\"preview\"])')", 30)

    def helped(b):
        _w4_press(b, ".page-title .info-link",
                  "(document.getElementById('help-panel-body') || {textContent: ''})"
                  ".textContent.trim().length > 80", 30)

    _group_a_boards("pending-panel", "OnboardPanel.dc.html", ((1440, 1.0), (1280, 1.0)))
    _group_a_boards("pending-plan", "ZtpPlan.dc.html", ((1440, 1.0),))
    import app as A
    with browser.Served(A.app) as served:
        rows(OPT.ZTP_ROW, "fetched_not_reached", OPT.ANSWERING)
        _group_a_page("pending-ztp", served, "/v2/device/bp1",
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("pending-help", served, "/v2/device/bp1", ((1440, 1.0),), act=helped)
        rows(dict(P.PENDING, state="overdue", age_seconds=2 * 86400), runs={
            "state": "ok", "error": "", "rows": [
                {"at": "2026-10-10T09:05:00Z", "kind": "verify", "device": "bp1",
                 "actor": "operator@example.invalid", "ok": False, "mgmt_ip": "192.0.2.60",
                 "steps": [{"step": "verify", "ok": False, "detail": "no answer"}],
                 "verify": {"state": "did_not_answer", "error": "no answer", "causes": []}}]})
        _group_a_page("pending-static", served, "/v2/device/bp1", ((1440, 1.0), (390, 2.0)))
        rows(P.PENDING)
        _group_a_page("pending-verify", served, "/v2/device/bp1", ((1440, 1.0), (390, 2.0)),
                      act=verify)
        _group_a_page("pending-verified", served, "/v2/device/bp1", ((1440, 1.0),),
                      act=verified)
        _group_a_page("pending-abandon", served, "/v2/device/bp1", ((1440, 1.0),), act=abandon)


def test_retired_page(tmp_path, monkeypatch):
    """A retired device's address (`retired.html`) beside the last card of board 12
    (`DevRetire.dc.html`, 1440 and 1280), on the retire tests' world (tests/test_retire.py's
    `world`, tests/test_device_retire_v2.py's `page`: r4 and r5 in 'Lab', a real repository,
    CSV, manifest and credential store): r5 retired through the real confirm as that file's
    test does, its address then opened; and its Onboard it again… pressed."""
    from tests import browser
    from tests import test_device_retire_v2 as RV
    from tests import test_retire as RT
    from tests import test_retire_screen as RS

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    world = _device_fx(RT.world, tmp_path, monkeypatch)
    page = _device_fx(RV.page, _device_fx(RS.screen, world, tmp_path, monkeypatch), monkeypatch)
    RS._export(page)
    RV._targets(monkeypatch, tmp_path, [("r4", "192.0.2.14")])
    _r, card = RV._card(page)
    r = page["client"].post("/v2/device/r5/retire/confirm", data=RV._vals(card))
    assert r.status_code == 200 and "r5 is retired" in r.get_data(as_text=True)

    def again(b):
        _w4_press(b, 'a[data-op="onboard"]',
                  "document.querySelector('#onboard-add input[name=hostname]')", 30)

    _group_a_boards("retired", "DevRetire.dc.html", ((1440, 1.0), (1280, 1.0)))
    import app as A
    with browser.Served(A.app) as served:
        _group_a_page("retired", served, "/v2/device/r5", ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("retired-again", served, "/v2/device/r5", ((1440, 1.0),), act=again)


#: C1346's relayed ZTP device, as tests/test_ztp_relayed.py plans it: the relay's check as the
#: plan reads it (TestTheChoiceInThePlan.RELAYED_CHECK), and the fields a person types.
_RELAYED_FIELDS = {"hostname": "edge1", "address_source": "ztp", "mgmt_ip": "198.51.100.2",
                   "mgmt_mask": "255.255.255.252", "mgmt_mac": "aa:bb:cc:00:04:02",
                   "manager_interface": "GigabitEthernet2", "manager_gateway": "198.51.100.1",
                   "role": "router", "domain": "example.net"}


def _fill(b, fields):
    """Set Add device's fields as a person does (each one's value, then its change event, so
    the card's CSS shows the rows the address source asks for); the platform is the first one
    the form offers."""
    b.js("var f = document.querySelector('#onboard-add form'); var v = arguments[0]; "
         "var p = f.querySelector('select[name=platform] "
         "option:not([value=\"\"]):not([disabled])'); "
         "if (p) { v = Object.assign({platform: p.value}, v); } "
         "Object.keys(v).forEach(function (k) { var e = f.querySelector('[name=' + k + ']'); "
         "e.value = v[k]; e.dispatchEvent(new Event('change', {bubbles: true})); }); return 1",
         fields)


def test_onboard_add_relayed(lab, monkeypatch):            # noqa: F811 (Save's lab)
    """Devices › Add device… (board E, `OnboardList.dc.html`'s "The devices", 1440 and 1280)
    after C1346: the card opened from Devices on Save's lab as a person opens it, then ZTP chosen
    so Route option (3) is drawn (None (D4), the default), then "The relay's own address" chosen
    with the relayed device's fields filled, then its review, planned behind the relay as
    tests/test_ztp_relayed.py plans it (the relay's check its RELAYED_CHECK, the relay's own
    address the gateway). The control: Static hides the row."""
    import re

    from tests import browser
    from tests.test_ztp_relayed import TestTheChoiceInThePlan as Choice

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import modules.settings_schema as ss
    from modules.nsot import listref
    from modules.nsot import onboard as O

    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    real = ss.get_setting
    # The schema's own IOS-XE mapping (Save's lab maps none), and the syslog block the schema's
    # defaults build with a syslog host (the relayed plan's test sets one).
    mapped = {"cisco-ios-xe": {"netmiko_device_type": "cisco_xe", "template_dir": "cisco-ios-xe"}}
    monkeypatch.setattr(ss, "get_setting", lambda k, *a, **kw: (
        mapped if k == "platform_map" else real(k, *a, **kw)))
    monkeypatch.setattr(O, "syslog_baseline", lambda list_name: (
        {"trap": "notifications", "origin_id": "hostname", "source_interface": "Loopback0",
         "hosts": ["192.0.2.10"], "heartbeat": 300}, ""))
    monkeypatch.setattr(O, "_name_in_manifest", lambda *a: (False, True))
    monkeypatch.setattr(O, "_name_in_netbox", lambda *a: (False, True))
    monkeypatch.setattr(O, "_ztp_check", lambda *a, **k: dict(Choice.RELAYED_CHECK))
    _group_a_boards("onboard-add", "OnboardList.dc.html", ((1440, 1.0), (1280, 1.0)))
    opened = "document.querySelector('#onboard-add input[name=hostname]')"
    shown = ("(function () { var e = document.querySelector('#f-ob-router'); "
             "return !!(e && e.offsetParent); })()")

    def add(b):
        _w4_press(b, 'a[data-op="onboard"]', opened, 30)

    def ztp(b):
        add(b)
        _fill(b, {"address_source": "ztp"})
        b.wait_for(f"return {shown}", 5)

    def relay(b):
        add(b)
        _fill(b, dict(_RELAYED_FIELDS, ztp_router="relay"))
        b.wait_for(f"return {shown}", 5)

    def review(b):
        relay(b)
        _w4_press(b, '#onboard-add button[data-op="onboard"]',
                  "!document.querySelector('#f-ob-hostname')", 30)
        # The review offers Create to the browser's person (no blocking reason), and the page is
        # shot from its top (a full-page shot draws the sticky bars where it was scrolled).
        assert b.js("var e = document.querySelector('#onboard-add button[data-op=onboard] "
                    ".op-idle'); return e ? e.textContent : ''") == "Create edge1"
        b.js("window.scrollTo(0, 0); return 1")

    def static(b):
        add(b)
        _fill(b, {"address_source": "static"})
        b.wait_for(f"return !{shown}", 5)

    import app as A
    # What the review draws, read by the test client from the same seams first: the relayed
    # plan's address claim with option 3 as chosen (Create is drawn for the browser's person).
    html = A.app.test_client().post("/v2/onboard/preview", data=dict(
        _RELAYED_FIELDS, list_name="Lab", platform="cisco-ios-xe",
        ztp_router="relay")).get_data(as_text=True)
    said = re.findall(r'<div class="notice[^"]*"[^>]*>(.*?)</div>', html, re.S)
    assert "ZTP behind the relay relay-a GigabitEthernet3 (198.51.100.1)" in html, said
    assert "offering option 3 (routers) 198.51.100.1, the relay&#39;s own address" in html
    widths = ((1440, 1.0), (1280, 1.0), (390, 2.0))
    with browser.Served(A.app) as served:
        _group_a_page("onboard-add-ztp", served, "/v2/devices", widths, act=ztp)
        _group_a_page("onboard-add-relay", served, "/v2/devices", ((1440, 1.0), (390, 2.0)),
                      act=relay)
        _group_a_page("onboard-add-review", served, "/v2/devices", ((1440, 1.0), (390, 2.0)),
                      act=review)
        _group_a_page("onboard-add-static", served, "/v2/devices", ((1440, 1.0),), act=static)


def test_dhcp_subnet_add_for_ztp(tmp_path, monkeypatch):
    """DHCP › Subnets › Add a subnet… (board C's section 4, `DhcpSubnets.dc.html`, 1440) after
    C1346: the empty form with For ZTP onboarding unticked, then ticked with a relayed prefix
    and its pool, previewed against tests/test_ztp_relayed.py's Kea (subnet 255 this host's,
    40 declared relayed) and its relay in intent (TestTheSubnetIsDeclaredAtAdd: relay-b
    GigabitEthernet2 on 198.51.100.4/30, helper 192.0.2.10), and the refusal a gateway draws
    on a ZTP subnet. The page under the card is test_dhcp's (the lab's Kea answers)."""
    import re
    from urllib.parse import urlencode

    from tests import browser
    from tests import test_dhcp_v2 as T
    from tests import test_ztp_relayed as TR

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    (tmp_path / "kea").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    # The page's network owns the Kea it shows (C1181), so the card may preview a change.
    monkeypatch.setattr("modules.list_settings.kea_owner",
                        lambda name: (name, "it sets its own Kea"))
    files = _device_fx(TR.kea_files, tmp_path / "kea")
    monkeypatch.setattr("modules.dhcp_reservations.main_config",
                        lambda list_name, family: files["main"])
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration",
                        lambda **kw: TR.FakeKea({255: files["direct"], 40: files["relayed"]}))
    value = T._value()
    intent = dict(T._s1_intent(), error="")
    intent["IPv4"] = dict(intent["IPv4"],
                          **TR.TestTheSubnetIsDeclaredAtAdd._intent()["IPv4"])
    value["intent"] = intent
    value["families"]["dhcp4"]["held"] = {"10": "mercury", "20": "mercury", "255": "ztp"}
    value["families"]["dhcp6"]["held"] = {"10": "mercury", "20": "mercury", "30": "mercury"}
    T._store(value)
    base = {"list": "Lab", "op": "add"}
    ztp = dict(base, family="IPv4", prefix="198.51.100.4/30",
               pool="198.51.100.6 - 198.51.100.6", ztp="1")
    import app as A
    client = A.app.test_client()
    form = client.get("/v2/dhcp/subnet?" + urlencode(base)).get_data(as_text=True)
    assert '<input type="checkbox" name="ztp" value="1"> For ZTP onboarding' in form
    html = client.get("/v2/dhcp/subnet?" + urlencode(ztp)).get_data(as_text=True)
    said = re.findall(r'<div class="dh-refuse"[^>]*><p>(.*?)</p>', html, re.S)
    assert 'name="ztp" value="1" checked' in html and "Add 198.51.100.4/30" in html, said
    assert "user-context: {&#34;mercury-ztp&#34;: &#34;relayed&#34;}" in html
    assert "for ZTP behind relay-b GigabitEthernet2 (198.51.100.5, its relay)" in html
    refused = client.get("/v2/dhcp/subnet?" + urlencode(dict(ztp, gateway="198.51.100.5")))
    assert "carries no gateway or DNS option (D4)" in refused.get_data(as_text=True)
    _group_a_boards("dhcp-subnet-add", "DhcpSubnets.dc.html", ((1440, 1.0),))
    with browser.Served(A.app) as served:
        _group_a_page("dhcp-subnet-add", served, "/v2/dhcp/subnet?" + urlencode(base),
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("dhcp-subnet-add-ztp", served, "/v2/dhcp/subnet?" + urlencode(ztp),
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("dhcp-subnet-add-ztp-refused", served, "/v2/dhcp/subnet?" + urlencode(
            dict(ztp, gateway="198.51.100.5")), ((1440, 1.0),))


def test_dhcp_relayed_ztp_subnet(tmp_path, monkeypatch):
    """C1377: DHCP › Subnets and Leases with a subnet Mercury's Add wrote for ZTP behind a relay
    (tests/test_dhcp_v2.py's `_RelayedKea`: the lab's Kea answers with subnet 40,
    198.51.100.0/29, declared relayed, onboarding's one reservation and two leases, and an IPv6
    subnet carrying the same mark), Kea's main files including Mercury's subnet files so the
    reader's own `held_by` says who holds each. Beside board C's section 1
    (`DhcpSubnets.dc.html`, 1440), which draws a Mercury row and ZTP's row and no relayed one."""
    from tests import browser
    from tests import test_dhcp_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    monkeypatch.setattr("modules.list_settings.kea_owner",
                        lambda name: (name, "it sets its own Kea"))
    from modules import dhcp_subnets as S
    mains = {}
    for family, key in (("IPv4", "subnet4"), ("IPv6", "subnet6")):
        main = tmp_path / f"kea-{key}.conf"
        main.write_text('{ "Dhcp": { "%s": <?include "%s"?> } }\n'
                        % (key, S.subnets_file(str(main), family)))
        mains[family] = str(main)
    monkeypatch.setattr("modules.dhcp_reservations.main_config",
                        lambda list_name, family: mains[family])
    T._store(T._value(kea=T._RelayedKea()))
    import app as A
    html = A.app.test_client().get("/v2/dhcp/view?list=Lab").get_data(as_text=True)
    assert 'aria-label="Remove 198.51.100.0/29"' in html and "1 reserved, 1 other" in html
    _group_a_boards("dhcp-relayed-ztp", "DhcpSubnets.dc.html", ((1440, 1.0),))
    with browser.Served(A.app) as served:
        _group_a_page("dhcp-relayed-ztp-sub", served, "/v2/dhcp?list=Lab",
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("dhcp-relayed-ztp-lea", served, "/v2/dhcp?list=Lab&tab=lea&open=dhcp4:40",
                      ((1440, 1.0), (390, 2.0)))


def test_dhcp_lease_release(tmp_path, monkeypatch):
    """C1403: DHCP › Leases with each row's Release lease… (subnet 10's group open), and the
    release card drawn from a real preview of 10.10.10.102 (tests/test_dhcp_leases.py's
    `LeaseKea`: the lab's captured leases), beside board A's Leases tab (`DhcpNetwork.dc.html`,
    1440), which draws no change control on a lease."""
    from tests import browser
    from tests import test_dhcp_v2 as T
    from tests.test_dhcp_leases import LeaseKea

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    monkeypatch.setattr("modules.list_settings.kea_owner",
                        lambda name: (name, "it sets its own Kea"))
    kea = LeaseKea({})
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: kea)
    T._store(T._value())
    import app as A
    card = "/v2/dhcp/lease?list=Lab&family=IPv4&address=10.10.10.102"
    assert "Release 10.10.10.102" in A.app.test_client().get(card).get_data(as_text=True)
    _group_a_boards("dhcp-lease-release", "DhcpNetwork.dc.html", ((1440, 1.0),))
    with browser.Served(A.app) as served:
        _group_a_page("dhcp-lease-release-lea", served, "/v2/dhcp?list=Lab&tab=lea&open=dhcp4:10",
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("dhcp-lease-release-card", served, card,
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
    assert kea.dels == [], "a shot released a lease"


def test_dhcp_delegated_prefix(tmp_path, monkeypatch):
    """C2090: DHCP › Leases with a delegated prefix (DHCPv6 IA_PD) drawn with its length
    (subnet 20's IPv6 group open), and its release card from a real preview, beside board A's
    Leases tab (`DhcpNetwork.dc.html`, 1440), which draws no delegated prefix. The delegation
    is tests/test_dhcp_delegated_prefix.py's: a captured lease made an IA_PD, every other lease
    the lab's capture."""
    from tests import browser
    from tests import test_dhcp_delegated_prefix as P
    from tests import test_dhcp_v2 as T
    from tests.test_dhcp_leases import LeaseKea

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    monkeypatch.setattr("modules.list_settings.kea_owner",
                        lambda name: (name, "it sets its own Kea"))
    kea = LeaseKea({})
    kea.leases["dhcp6"] = P._with_pd(kea.leases["dhcp6"])
    monkeypatch.setattr("modules.integrations.kea.KeaIntegration", lambda **kw: kea)
    T._store(T._value(kea=P.DelegatingKea()))
    import app as A
    card = f"/v2/dhcp/lease?list=Lab&family=IPv6&address={P.PREFIX}"
    assert f"Release {P.SHOWN}" in A.app.test_client().get(card).get_data(as_text=True)
    _group_a_boards("dhcp-delegated-prefix", "DhcpNetwork.dc.html", ((1440, 1.0),))
    with browser.Served(A.app) as served:
        _group_a_page("dhcp-delegated-prefix-lea", served,
                      "/v2/dhcp?list=Lab&tab=lea&open=dhcp6:20",
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _group_a_page("dhcp-delegated-prefix-card", served, card,
                      ((1440, 1.0), (1280, 1.0), (390, 2.0)))
    assert kea.dels == [], "a shot released a lease"


def _heal_world(tmp_path, monkeypatch):
    """Board H's world (H9): tests/test_heal_tab_v2.py's store with Default marked lab and in
    dry run (confirmed with a reason), a team told about it holding a verified address, an
    address whose code waits, and a verified webhook whose last delivery failed (a fake
    receiver answering 503: no shot touches a network)."""
    import types

    from modules import heal_notify
    from modules.heal import policy as H
    from modules.notify import delivery, teams, webhook
    from modules.sdn import modes as MD
    from tests.test_sdn_connections import make_networks

    make_networks(tmp_path, monkeypatch)
    monkeypatch.setattr(webhook, "POST", lambda url, **kw: types.SimpleNamespace(status_code=503))
    monkeypatch.setattr(delivery, "SLEEP", lambda s: None)
    MD.set_stage("Default", "lab", actor="operator@example.com", actor_verified="access",
                 reason="the course lab's network")
    p = H.plan("Default", {"heal_mode": "dry_run"})
    H.apply("Default", {"heal_mode": "dry_run"}, p["fingerprint"],
            reason="dry run every fix kind before the lab walks", actor="operator@example.com",
            actor_verified="access", person=True)
    team = teams.add_team("Default on-call", by="operator@example.com")["team"]
    for address, verify in (("noc@example.com", True), ("engineer@example.com", False)):
        dest = teams.add_email(team, address, by="operator@example.com")["destination"]
        code = teams.issue_code(team, dest, by="operator@example.com")
        if verify:
            teams.confirm_code(team, dest, code, by="operator@example.com")
            teams.set_enabled(team, dest, True, by="operator@example.com")
    hook = teams.add_webhook(team, "https://192.0.2.40/hooks/ticketing", "S" * 24,
                             by="operator@example.com", name="ticketing")["destination"]
    code = teams.issue_code(team, hook, by="operator@example.com")
    teams.confirm_code(team, hook, code, by="operator@example.com")
    teams.set_enabled(team, hook, True, by="operator@example.com")
    delivery.send_test(team, hook, by="operator@example.com")
    heal_notify.save("Default", team, [k for k, _w, _c in heal_notify.CHOICES],
                     actor="operator@example.com",
                     loaded=heal_notify.drawn(heal_notify.read("Default")))


def test_heal_tab(tmp_path, monkeypatch):
    """Board H, artboard A (heal-to-intent.html, 1440) beside Settings · Default › Self-healing
    at rest (`heal-tab`), and with Auto chosen in the mode's dropdown, its modal open over the
    page with the 24 h quick choice and a reason, so What this changes and the confirm are
    drawn in the modal (`heal-tab-change`; C3158)."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _heal_world(tmp_path, monkeypatch)
    from modules.heal import policy as H
    p = H.plan("Default", {"heal_kinds_auto": ["added_line"]})
    H.apply("Default", {"heal_kinds_auto": ["added_line"]}, p["fingerprint"], reason="C3 passed",
            actor="operator@example.com", actor_verified="access", person=True)
    # The fork's step 9c (board self-healing): the panel is Incidents › Self-healing's Guards
    # tab, which Settings' Self-healing tab opens.
    page = "/v2/self-healing?tab=guards&list=Default"
    until = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(time.time() + 5 * 86400))

    def change(b):
        # C3158: the mode's dropdown chooses Auto, whose modal opens anchored to it; its 24 h
        # quick choice is drawn into the picker in the viewer's zone, with its UTC beside it.
        b.js("var s = document.getElementById('heal-mode-pick'); s.value = 'auto';"
             " s.dispatchEvent(new Event('change', {bubbles: true})); return 1")
        b.wait_for("return document.getElementById('heal-mode-auto').open")
        b.js("var d = document.getElementById('heal-mode-auto');"
             "d.querySelector('[name=reason]').value = "
             "'Lab walks: Tier 1 kinds whose scenarios passed in dry run';"
             "var r = d.querySelector('input[name=heal_mode_for][value=\"24\"]'); r.checked = true;"
             "r.dispatchEvent(new Event('change', {bubbles: true})); return 1")
        b.wait_for("return !!document.querySelector('#heal-mode-auto-preview .heal-changes')"
                   " && document.getElementById('heal-until-local').value !== ''")

    import app as A
    with browser.Served(A.app) as served:
        _shoot("heal-tab", "heal-to-intent.html", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
        _shoot("heal-tab-change", "", lambda w: page, served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=change)
    # The shot's change is the real one: its preview and confirm put Auto in force.
    import json
    c = A.app.test_client()
    data = {"part": "mode", "heal_mode": "auto", "heal_mode_until": until}
    pv = c.post("/v2/settings/network/Default/heal/preview", data=data).get_json()
    r = c.post("/v2/settings/network/Default/heal",
               data=dict(data, fingerprint=pv["fingerprint"], seen=json.dumps(pv["operands"]),
                         reason="Lab walks: Tier 1 kinds whose scenarios passed in dry run"))
    assert r.status_code == 200 and H.current("Default")["mode"] == "auto"


def test_notifications(tmp_path, monkeypatch):
    """Board H, artboard B (heal-to-intent.html, 1440) beside Settings › Installation ›
    Notifications with the relay set, a team of two addresses (one verified, one with its code
    waiting) and a webhook whose last delivery failed (`notifications`)."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    _heal_world(tmp_path, monkeypatch)
    from modules import credentials
    from modules.settings_schema import write_settings
    assert write_settings({"notify_smtp_host": "smtp.example.com",
                           "notify_smtp_username": "mercury@example.com",
                           "notify_smtp_from": "mercury@example.com"}, actor="t")["ok"]
    credentials.set_notify_secret("relay", "Relay-Placeholder-Shot-Pw")
    import app as A
    with browser.Served(A.app) as served:
        _shoot("notifications", "", lambda w: "/v2/settings/installation?tab=notifications",
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))
    # The shot's world is the real store: a code typed back verifies the waiting address.
    from modules.notify import teams
    team, = teams.read()["teams"]
    waiting = next(d for d, v in teams.read()["teams"][team]["destinations"].items()
                   if v.get("code"))
    code = teams.issue_code(team, waiting, by="operator@example.com")
    r = A.app.test_client().post(
        f"/v2/settings/installation/notify/teams/{team}/{waiting}/verify", data={"code": code})
    assert r.status_code == 200
    assert teams.read()["teams"][team]["destinations"][waiting]["enabled"]


def test_heal_proposal(tmp_path, monkeypatch):
    """Board H, artboard E (heal-to-intent.html, 1440) beside Needs attention holding a real
    proposal on edge-b (tests/test_heal_propose.py's R8: a changed OSPF router-id, its reset
    measured by the test record), Review the fix… pressed so the card is read and drawn in the
    row with a reason typed (`heal-proposal`). Only heal's source is read, so the shot is the
    row and its card."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import json

    from modules import attention
    from modules.nsot import privileged
    from tests.test_heal_policy import confirm, mark
    from tests.test_heal_propose import PLATFORM, R8, FakeApproved, proposed
    from tests.test_sdn_connections import make_networks
    # tests/test_heal_decide.py's `lab`: Default marked lab, in dry run, nothing held.
    make_networks(tmp_path, monkeypatch)
    mark("Default")
    confirm("Default", heal_mode="dry_run")
    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          ("modules.heal.propose.Sources", lambda net: FakeApproved(R8))):
        monkeypatch.setattr(target, value)
    rows = {k: {"prompt": "Reset OSPF process 1? [no]:", "answer": "yes", "settle_s": 40,
                "device": "r2", "at": "2026-11-10T00:00:00Z"} for k in privileged.PROCESS_RESETS}
    record = tmp_path / "privileged_measured.json"
    record.write_text(json.dumps({"by_dialect": {PLATFORM: rows}, "unmeasured": {}}))
    monkeypatch.setattr(privileged, "RESET_MEASURED_FILE", str(record))
    d = proposed()
    monkeypatch.setattr(attention, "SOURCES", [attention.heal_source])

    def review(b):
        # Review the fix… on the row's line: its card in a modal anchored to it (C3545).
        b.js("document.querySelector('button[data-next-acts=heal_proposal][data-modal-open]')"
             ".click(); return 1")
        b.wait_for("return !!document.querySelector("
                   "'dialog[open] .heal-prop .heal-form [name=reason]')")
        b.js("document.querySelector('.heal-prop .heal-form [name=reason]').value = "
             "'the duplicate router-id from the console change'; return 1")

    import app as A
    with browser.Served(A.app) as served:
        _shoot("heal-proposal", "", lambda w: "/v2/", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=review)
    # The shot's card is the real one: its hash, sent with a reason, is what Approve binds to.
    started = []
    monkeypatch.setattr("modules.heal.propose.start",
                        lambda n, taken, approval, **kw: started.append(approval) or "j-1")
    from modules.heal import propose
    v = propose.view("Default", d["id"])
    r = A.app.test_client().post(f"/v2/network/Default/heal/proposal/{d['id']}/approve",
                                 data={"hash": v["hash"], "reason": "the duplicate router-id"
                                       " from the console change"})
    assert r.status_code == 200 and started[0]["hash"] == v["hash"]
    from modules.heal import decisions
    # Artboard E's second row (C2471): a rolled-back heal halts Default; Lift the halt… opens
    # the row, a reason is typed, and the shot is taken (`heal-halt`); then Lift the halt is
    # pressed in the browser and its answer drawn in place.
    h = decisions.halt("Default", guard=14, name="a rolled-back heal",
                       words="the heal of edge-b (hd-1) was rolled back: verify read OSPF 3 "
                             "before, 2 after the settle window",
                       operands={"decision": "hd-1", "device": "edge-b"})

    def lift(b):
        # Lift the halt… on the row's line: its card in a modal anchored to it (C3545).
        b.js("document.querySelector('button[data-next-acts=heal_halt][data-modal-open]')"
             ".click(); return 1")
        b.wait_for("return !!document.querySelector('dialog[open] .heal-halt "
                   "input[name=reason]')")
        b.js("document.querySelector('.heal-halt input[name=reason]').value = "
             "'the statement belongs in intent now'; return 1")

    with browser.Served(A.app) as served:
        _shoot("heal-halt", "", lambda w: "/v2/", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=lift)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/"))
            lift(b)
            # Enter in the reason submits nothing (C2472): no form owns it.
            assert b.js("return document.querySelector('.heal-halt input[name=reason]').form "
                        "=== null")
            b.js("document.querySelector('.heal-halt button[hx-include]').click(); return 1")
            b.wait_for("return /Lifted by you/.test((document.querySelector('.heal-halt') || "
                       "{}).textContent || '')", 15)
    assert decisions.halted("Default") == {}


def test_read_account_and_ai_classes(tmp_path, monkeypatch):
    """Board H, artboard N (heal-to-intent.html, 1440; H28): Credentials › Profiles' Read-only
    account card with Default's read-only account set by a person and a role profile without
    one (`read-account`), its form open on Set the read-only account… (`read-account-form`),
    and Settings · Default › Network's What AI may send with device state off, then Turn on…
    pressed and a reason typed (`ai-classes`, `ai-classes-on`). The board is the artboard
    read from its file; the shots are the page's."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import credentials
    from tests.test_sdn_connections import make_networks

    make_networks(tmp_path, monkeypatch)
    credentials.save_profile("default", "admin", "Deploy-Pass-5531", "")
    credentials.save_profile("role:router", "netops", "Deploy-Pass-7720", "")
    credentials.set_read_account("default", "mercury-ro", "ReadOnly-Pass-8812",
                                 actor="operator@example.com", verified="access")

    def open_form(b):
        b.js("document.querySelector('[data-read-account=\"role:router\"] a.btn').click(); "
             "return 1")
        b.wait_for("return !!document.querySelector('#cred-read input[name=password]')")

    def turn_on(b):
        b.js("document.querySelector('[data-ai-class=\"device_state\"] a.btn').click(); "
             "return 1")
        b.wait_for("return !!document.querySelector('#ai-classes input[name=reason]')")
        b.js("document.querySelector('#ai-classes input[name=reason]').value = "
             "'Lab 10: the AI analysis reads r2 and s1'; return 1")

    import app as A
    widths = ((1440, 1.0), (1280, 1.0), (390, 2.0))
    with browser.Served(A.app) as served:
        _shoot("read-account", "", lambda w: "/v2/credentials/profiles?list=Default", served,
               widths=widths)
        _shoot("read-account-form", "", lambda w: "/v2/credentials/profiles?list=Default",
               served, widths=widths, act=open_form)
        _shoot("ai-classes", "", lambda w: "/v2/settings/network/Default?tab=network", served,
               widths=widths)
        _shoot("ai-classes-on", "", lambda w: "/v2/settings/network/Default?tab=network",
               served, widths=widths, act=turn_on)


def test_heal_mark(tmp_path, monkeypatch):
    """Board H, artboard C's dry-run record (heal-to-intent.html, 1440) beside History, kind
    Self-healing, holding a real dry-run decision on edge-b (tests/test_heal_mark_and_held.py's
    `dry_run`: an added static route, Default in dry run): the row opened and Wrong… opened with
    a reason typed (`heal-mark`); then Right pressed in the browser and its answer read in
    place (C2399)."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from tests.test_heal_mark_and_held import dry_run
    from tests.test_heal_policy import confirm, mark
    from tests.test_sdn_connections import make_networks
    # tests/test_heal_decide.py's `lab`: Default marked lab, in dry run, nothing held.
    make_networks(tmp_path, monkeypatch)
    mark("Default")
    confirm("Default", heal_mode="dry_run")
    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          # edge-b is the decision's lab device, in no inventory of Default.
                          ("modules.history_sources._mine", lambda ctx, device: True)):
        monkeypatch.setattr(target, value)
    d = dry_run()
    card = f"#heal-mark-{d['id']}"

    def wrong(b):
        b.js("document.querySelector('details.tl-row[data-kind=heal]').open = true; return 1")
        b.wait_for(f"return !!document.querySelector('{card}')")
        # Wrong…'s modal (C3545), opened by its button, the reason typed in it.
        b.js(f"document.querySelector('{card} button.heal-mark-wrong').click(); "
             f"document.querySelector('{card} input[name=why]').value = "
             "'the route was a planned change'; return 1")
        b.wait_for(f"return document.querySelector('{card} dialog.modal').open")

    import app as A
    with browser.Served(A.app) as served:
        _shoot("heal-mark", "", lambda w: "/v2/history?kind=heal&since=", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)), act=wrong)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/history?kind=heal&since="))
            b.js("document.querySelector('details.tl-row[data-kind=heal]').open = true; "
                 "return 1")
            b.js(f"document.querySelector('{card} button[hx-vals*=yes]').click(); return 1")
            b.wait_for(f"return /Marked right by you/.test((document.querySelector('{card}') "
                       "|| {}).textContent || '')", 15)
    from modules.heal import decisions
    assert decisions.find("Default", d["id"])["mark"]["right"] is True


def test_incident(tmp_path, monkeypatch):
    """Board incident-page, part B (text only, kept with the operator's reports: no board file
    to shoot beside it): one incident's own page as built, on the heal's lab
    (tests/test_incident_page.py's planted incidents, each by the heal modules' own writers,
    each on a lab of its own): a heal done with no human (`incident-healed`, the board's B2),
    a heal rolled back, its verify failed (`incident-failed`, B3's shape), a can't-fix
    standing in dry run (`incident-open`, B1 without a known fix) and an id no record holds
    (`incident-unknown`), each at 1920 (the board's E1), 1280 and phone width."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from tests import test_incident_page as T
    from tests.test_heal_policy import confirm, mark
    from tests.test_sdn_connections import make_networks

    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          ("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"]),
                          ("modules.device.load_saved_devices",
                           lambda path=None: [dict(T.EDGE)]),
                          ("modules.integration_groups.network_names", lambda: ["Default"])):
        monkeypatch.setattr(target, value)
    import app as A
    for name, plant in (("incident-healed", T.healed), ("incident-failed", T.rolled_back),
                        ("incident-open", T.cant_fix),
                        ("incident-unknown", lambda: "hi-000000000000")):
        # tests/test_heal_decide.py's `lab`, one per state: Default marked lab, in dry run.
        folder = tmp_path / name
        folder.mkdir()
        make_networks(folder, monkeypatch)
        mark("Default")
        confirm("Default", heal_mode="dry_run")
        iid = plant()
        kept = (T.I.read("Default"), T.SL.read("Default"))
        with browser.Served(A.app) as served:
            _shoot(name, "", lambda w, i=iid: f"/v2/incident/{i}?list=Default", served,
                   widths=((1920, 1.0), (1280, 1.0), (390, 2.0)))
            from tests.browser import Browser
            with Browser() as b:
                b.go(served.url(f"/v2/incident/{iid}?list=Default"))
                b.wait_for("return !!document.querySelector('main h1')")
        # The page is a read: shot at three widths and opened once more, with every fragment
        # its frame asks for, the heal's stores are as they were.
        assert (T.I.read("Default"), T.SL.read("Default")) == kept, name


def test_incident_queue(tmp_path, monkeypatch):
    """Board incident-queue (the UX fork's step 9b, docs/boards/incident-queue.html): the
    Incidents list as the queue with one case drawn beside it, at 1440 (A), 1280 (A), and at
    phone width the list alone (C, no case: under the split's width a case opens its own
    page). The incidents are tests/test_incidents_list_v2.py's captured stores (a heal done,
    a heal rolled back that needs a person, a can't-fix with a related incident watching),
    planted on one lab; the case is the can't-fix."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from tests import test_incident_page as T

    docs = _incident_world(tmp_path, monkeypatch)
    import app as A
    case = docs[2]["page"]
    kept = (T.I.read("Default"), T.SL.read("Default"))
    with browser.Served(A.app) as served:
        _shoot("incident-queue", "incident-queue.html",
               lambda w: "/v2/incidents?list=Default" + (f"&case={case}" if w >= 1100 else ""),
               served, widths=((1440, 1.0), (1280, 1.0), (390, 2.0)),
               settled="document.querySelector('#inc-case #incident-live') ||"
                       " window.innerWidth < 1100")
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1440, "height": 1000})
            b.go(served.url(f"/v2/incidents?list=Default&case={case}"))
            shown = b.wait_for("var p = document.getElementById('inc-case');"
                               " return p && p.querySelector('#incident-live') && p.dataset.case")
    # The shot is of the case it names, drawn beside the queue; and the page is a read: the
    # heal's stores are as they were.
    assert shown == case, shown
    assert (T.I.read("Default"), T.SL.read("Default")) == kept


def _incident_world(tmp_path, monkeypatch) -> list:
    """Default in dry run with tests/test_incidents_list_v2.py's captured stores planted (a
    heal done, a heal rolled back that needs a person, a can't-fix with a related incident
    watching), as the incident boards are drawn; the planted documents, in that order."""
    from tests import test_incident_page as T
    from tests import test_incidents_list_v2 as LV
    from tests.test_heal_policy import confirm, mark
    from tests.test_sdn_connections import make_networks

    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          ("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"]),
                          ("modules.device.load_saved_devices",
                           lambda path=None: [dict(T.EDGE)]),
                          ("modules.integration_groups.network_names", lambda: ["Default"])):
        monkeypatch.setattr(target, value)
    make_networks(tmp_path, monkeypatch)
    mark("Default")
    confirm("Default", heal_mode="dry_run")
    docs = [LV._load(n) for n in ("healed", "closed_unconfirmed", "busy")]
    LV.plant(docs)
    return docs


def test_self_healing(tmp_path, monkeypatch):
    """Board self-healing (the UX fork's step 9c, docs/boards/self-healing.html): Incidents ›
    Self-healing's four tabs in the incident boards' world (`_incident_world`): the Overview
    (A) and Guards (B) at 1280 and phone width, Fixes and Runs (C, D) at 1280, Runs once its
    timeline has loaded in place."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from tests import test_incident_page as T

    _incident_world(tmp_path, monkeypatch)
    import app as A
    kept = (T.I.read("Default"), T.SL.read("Default"))
    base = "/v2/self-healing?list=Default"
    with browser.Served(A.app) as served:
        _shoot("self-healing", "self-healing.html", lambda w: base, served)
        _shoot("self-healing-guards", None, lambda w: base + "&tab=guards", served)
        _shoot("self-healing-fixes", None, lambda w: "/v2/fixes?list=Default", served,
               widths=((1280, 1.0),))
        loaded = "document.querySelector('.sh-body #hist-timeline')"
        _shoot("self-healing-runs", None, lambda w: base + "&tab=runs", served,
               widths=((1280, 1.0),), settled=loaded)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url(base + "&tab=runs"))
            runs = b.wait_for(f"var t = {loaded}; return t && t.id")
    # Runs drew History's timeline in place; and the page is a read: the heal's stores are as
    # they were.
    assert runs == "hist-timeline", runs
    assert (T.I.read("Default"), T.SL.read("Default")) == kept


def test_monitoring_overview(tmp_path, monkeypatch):
    """Board monitoring-overview (the UX fork's step 10a, docs/boards/monitoring-overview.html):
    Monitoring › Overview at 24 h with every chart held (A, at 1280 and phone width), the
    charts the fleet-charts reader's answers to the lab Prometheus's captures
    (tests/test_monitoring_overview.py's stand-in) and Availability the ring; then the network
    with no metrics store (B). Once every chart has drawn."""
    from types import SimpleNamespace

    from tests import browser
    from tests import test_logs_v2 as L
    from tests import test_monitoring_overview as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import history_promq as HP
    from modules.readers import fleet_charts as F

    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), L.MANAGED)])
    monkeypatch.setattr("modules.history_promq._now", lambda: T.NOW)
    monkeypatch.setattr("modules.monitoring_overview._clock", lambda: T.NOW)
    HP.forget()
    state = {"fleet-charts": F.read("Lab", now=T.NOW, client=T.FleetProm()),
             "reachability": T.REACH, "job-health": T.HEALTH}
    HP.forget()
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 120))
    monkeypatch.setattr("modules.device_page._cached",
                        lambda reader, list_name="": (state[reader], at, "")
                        if reader in state else (None, None, "not read"))
    drawn = "document.querySelectorAll('.mo-panel .panel-wait').length === 0"
    import app as A
    base = "/v2/monitoring/overview?list=Lab&range=24h"
    with browser.Served(A.app) as served:
        _shoot("monitoring-overview", "monitoring-overview.html", lambda w: base, served,
               settled=drawn)
        state["fleet-charts"] = {"configured": False, "read_at": T.NOW, "ranges": {}}
        _shoot("monitoring-overview-unconfigured", None,
               lambda w: base.replace("24h", "1h"), served, widths=((1280, 1.0),),
               settled=drawn)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url(base))
            left = b.wait_for(f"return {drawn} && document.querySelectorAll('.mo-panel').length")
    # Every chart the page held was drawn: none still waits; and the page is a read: the
    # network's folder holds nothing it wrote.
    assert left == 1, left
    assert os.listdir(tmp_path / "lab") == []


def test_monitoring_explore(tmp_path, monkeypatch):
    """Board monitoring-explore (the UX fork's step 10b, docs/boards/monitoring-explore.html):
    Monitoring › Explore asked, the sentence leading the metrics builder over the builder
    tests' stand-in for the lab Prometheus (tests/test_history_ask_metrics.py), at 1280 and
    phone width (A, C); then a slot pressed, its row opened (B). Once the answer has drawn."""
    from types import SimpleNamespace

    from tests import browser
    from tests import test_history_ask_logs as LQ
    from tests import test_history_ask_metrics as T
    from tests import test_logs_v2 as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from urllib.parse import urlencode

    from modules import history_logq
    from modules import history_promq as HP

    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), L.MANAGED)])
    monkeypatch.setattr("modules.history_promq._now", lambda: T.NOW)
    prom = T.FakeProm()
    monkeypatch.setattr("modules.history_promq._client", lambda list_name, wait=125.0: prom)
    monkeypatch.setattr("modules.history_logq._client",
                        lambda list_name, wait=65.0: LQ.FakeLoki())
    HP.forget()
    history_logq.forget()
    drawn = ("!document.querySelector('#lq[aria-busy]') && "
             "document.querySelectorAll('#lq .panel-wait').length === 0")
    import app as A
    base = "/v2/history/query/ask/metrics?" + urlencode(dict(T.BOARD, list="Lab", ask="1"),
                                                         doseq=True)
    try:
        with browser.Served(A.app) as served:
            _shoot("monitoring-explore", "monitoring-explore.html", lambda w: base, served,
                   settled=drawn)

            def press_for(b):
                b.js("document.querySelector('[data-pq-slot=\"for\"]').click()")
            _shoot("monitoring-explore-slot", None, lambda w: base, served,
                   widths=((1280, 1.0),), settled=drawn, act=press_for)
            from tests.browser import Browser
            with Browser() as b:
                b.go(served.url(base))
                b.wait_for(f"return {drawn}")
                b.js("document.querySelector('[data-pq-slot=\"for\"]').click()")
                opened = b.wait_for("return location.hash")
    finally:
        HP.forget()
        history_logq.forget()
    # Pressing a slot opens its row: the address names the builder's Devices row.
    assert opened == "#pq-row-dev", opened
    assert os.listdir(tmp_path / "lab") == []


def test_monitoring_logs(tmp_path, monkeypatch):
    """Board monitoring-logs (the UX fork's step 10c, docs/boards/monitoring-logs.html):
    Monitoring › Logs, live, its minutes drawn and a repeat folded across the window, at 1280
    and phone width (A, C); a folded line opened (B); one minute pressed. Fed by the logs-tail
    reader's value built from real lines of the lab's Loki (tests/test_logs_tail's fixtures),
    as test_logs_tail is."""
    from tests import browser
    from tests import test_logs_tail as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    from modules import reader_job
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: reader_job.read_cached(name))
    monkeypatch.setattr("modules.reader_job.store_path",
                        lambda name: str(tmp_path / "readers" / f"{name}.json"))
    path = reader_job.store_path("logs-tail")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"last_attempt": {"at": "2026-10-11T18:20:17Z", "ok": True, "error": ""},
                   "last_good": {"value": T._read(), "value_at": "2026-10-11T18:20:12Z"}}, fh)
    import app as A

    def open_run(b):
        b.js("var d = document.querySelector('details.lg-run-d'); if (d) d.open = true;")
    with browser.Served(A.app) as served:
        _shoot("monitoring-logs", "monitoring-logs.html", lambda w: "/v2/logs?list=Lab", served)
        _shoot("monitoring-logs-open", None, lambda w: "/v2/logs?list=Lab", served,
               widths=((1280, 1.0),), act=open_run)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/logs?list=Lab"))
            b.wait_for("return document.querySelectorAll('[data-lt-minute]').length === 15")
            b.js("document.querySelectorAll('a.lt-bar')[13].dispatchEvent(new MouseEvent("
                 "'click', {bubbles: true}))")
            shown = b.wait_for("return document.querySelector('a.lt-bar.on') && "
                               "location.search")
    # Pressing a minute shows its lines: the address names that minute.
    assert "min=" in shown, shown
    assert os.listdir(tmp_path / "lab") == []


def test_settings_menu(networks):  # noqa: F811
    """Board settings-menu (the UX fork's step 11a, docs/boards/settings-menu.html): a
    network's Integrations with the menu beside it at 1280 and phone width (A, C), Mercury ›
    Connections (B), and Change pressed, the picker open. The settings tests' four networks
    (tests/test_settings_v2.py, `networks`)."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    def change(b):
        b.js("document.querySelector('.set-menu .scope-pick > summary').click()")
    with browser.Served(A.app) as served:
        _shoot("settings-menu", "settings-menu.html",
               lambda w: "/v2/settings/network/Branch?tab=integrations", served)
        _shoot("settings-menu-mercury", None, lambda w: "/v2/settings/installation", served,
               widths=((1280, 1.0),))
        _shoot("settings-menu-change", None, lambda w: "/v2/settings/network/Branch", served,
               widths=((1280, 1.0),), act=change)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/settings/network/Branch?tab=integrations"))
            b.js("Array.prototype.filter.call(document.querySelectorAll('.set-menu-i'),"
                 " function (a) { return a.textContent === 'Connections'; })[0].click()")
            # Waited for until the page has left Integrations (its own item is marked too).
            landed = b.wait_for("return location.pathname.indexOf('/network/') < 0 &&"
                                " document.querySelector('.set-menu-i.on') &&"
                                " location.pathname + '|' +"
                                " document.querySelector('.set-menu-i.on').textContent")
    # Pressing a Mercury item opens its page, marked there.
    assert landed == "/v2/settings/installation|Connections", landed


def test_settings_integrations(networks):  # noqa: F811
    """Board settings-integrations (the UX fork's step 11b,
    docs/boards/settings-integrations.html): a network's Integrations, every card one line, at
    1280 and phone width (A, D); its failing Grafana opened by Fix (B); Default's Kea opened by
    Set up (C). The integrations reader's value is stored from the card tests' probes
    (tests/test_settings_integration_cards.py, `_store`)."""
    from tests import browser
    from tests.test_settings_integration_cards import _store

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    _store()

    def fix(b):
        b.js("document.querySelector('#card-grafana .set-fold > summary').click()")

    def set_up(b):
        b.js("document.querySelector('#card-kea .set-fold > summary').click()")
    with browser.Served(A.app) as served:
        _shoot("settings-integrations", "settings-integrations.html",
               lambda w: "/v2/settings/network/Branch?tab=integrations", served)
        _shoot("settings-integrations-fix", None,
               lambda w: "/v2/settings/network/Branch?tab=integrations", served,
               widths=((1280, 1.0),), act=fix)
        _shoot("settings-integrations-setup", None,
               lambda w: "/v2/settings/network/Default?tab=integrations", served,
               widths=((1280, 1.0),), act=set_up)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/settings/network/Branch?tab=integrations"))
            # `checkVisibility`: a closed details' content keeps its boxes under Firefox's
            # content-visibility, so offsetParent cannot tell.
            shut = b.js("return !document.querySelector('#card-grafana form')"
                        ".checkVisibility()")
            fix(b)
            shown = b.js("return document.querySelector('#card-grafana .set-fold').open &&"
                         " document.querySelector('#card-grafana form').checkVisibility()"
                         " && document.querySelector('#card-grafana .set-fold-open')"
                         ".checkVisibility()")
    # Its fields are hidden until Fix is pressed, then shown with Close.
    assert (shut, shown) == (True, True)


def test_settings_inherited(networks):  # noqa: F811
    """Board settings-inherited (the UX fork's step 11c, docs/boards/settings-inherited.html):
    Lab-3's Loki, every value Default's, opened, at 1280 and phone width (A, D); Override
    pressed on its URL, the switch to its own previewed with that field focused (B); Branch's
    own Grafana opened, its other choices links (C)."""
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    import app as A

    opened = "!!document.querySelector('#card-loki .set-fold')"

    def open_loki(b):
        b.js("document.querySelector('#card-loki .set-fold > summary').click()")

    def override(b):
        open_loki(b)
        b.js("document.querySelector('#card-loki a.set-over[href*=\"focus=loki_url\"]').click()")
        b.wait_for("var c = document.getElementById('card-loki');"
                   "return !!c && c.className.indexOf('op-card') >= 0 &&"
                   " !document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')", 15)

    def open_grafana(b):
        b.js("document.querySelector('#card-grafana .set-fold > summary').click()")
    with browser.Served(A.app) as served:
        _shoot("settings-inherited", "settings-inherited.html",
               lambda w: "/v2/settings/network/Lab-3?tab=integrations", served,
               settled=opened, act=open_loki)
        _shoot("settings-inherited-override", None,
               lambda w: "/v2/settings/network/Lab-3?tab=integrations", served,
               widths=((1280, 1.0),), settled=opened, act=override)
        _shoot("settings-inherited-own", None,
               lambda w: "/v2/settings/network/Branch?tab=integrations", served,
               widths=((1280, 1.0),), act=open_grafana)
        from tests.browser import Browser
        with Browser() as b:
            b.go(served.url("/v2/settings/network/Lab-3?tab=integrations"))
            override(b)
            focused = b.js("return document.activeElement && document.activeElement.id")
            wide = b.js("var f = document.activeElement.getBoundingClientRect(),"
                        " p = document.activeElement.closest('.op-part > div')"
                        ".getBoundingClientRect(); return [f.width, p.width]")
    # Override opens the switch to its own with the value pressed ready to type, the field as
    # wide as its part's column (under the side menu it was a few characters wide).
    assert focused == "f-loki_url", focused
    assert wide[0] >= 0.9 * wide[1], wide


def test_map_canvas(tmp_path, monkeypatch):
    """Board map-canvas (the UX fork's step 12a, docs/boards/map-canvas.html): the Map filling
    the page at 1280 with its drawer (A), the drawer closed (B), ? open (C) and the phone's Map
    tab (D), the topology reader's value built from the real captures (tests/test_topology_v2's
    `_store` and `_value`)."""
    from tests import browser
    from tests.test_topology_v2 import _store, _value

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    _store(_value())
    import app as A

    drawn = "!!document.querySelector('#topo .topo-map')"

    def hide(b):
        b.js("document.querySelector('.topo-drawer-t > summary').click()")

    def legend(b):
        b.js("document.querySelector('.topo-help > summary').click()")
    with browser.Served(A.app) as served:
        _shoot("map-canvas", "map-canvas.html", lambda w: "/v2/topology?list=Lab"
               + ("&tab=map" if w < 480 else ""), served, settled=drawn)
        _shoot("map-canvas-closed", None, lambda w: "/v2/topology?list=Lab", served,
               widths=((1280, 1.0),), settled=drawn, act=hide)
        _shoot("map-canvas-help", None, lambda w: "/v2/topology?list=Lab", served,
               widths=((1280, 1.0),), settled=drawn, act=legend)
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(served.url("/v2/topology?list=Lab"))
            b.wait_for(f"return {drawn}", 15)
            box = "document.querySelector('.topo-scroll').getBoundingClientRect()"
            open_ = b.js(f"var m = {box}, a = document.querySelector('.topo-aside')"
                         ".getBoundingClientRect(), v = document.querySelector('.topo-mini-view');"
                         " return [m.top, m.bottom, window.innerHeight, a.width > 0,"
                         " +v.getAttribute('width') > 0]")
            mini = "return +document.querySelector('.topo-mini-view').getAttribute('width')"
            wide = b.js(mini)
            b.js("document.querySelector('[data-topo-zoom=\"in\"]').click()")
            b.wait_for(f"return ({mini[7:]}) < {wide} * 0.8", 5)
            hide(b)
            b.wait_for("return !document.querySelector('.topo-drawer-t').open", 5)
            shut = b.js("return document.querySelector('.topo-aside').checkVisibility()")
            before = b.js("return document.querySelector('.topo-legend').checkVisibility()")
            legend(b)
            shown = b.js("return document.querySelector('.topo-legend').checkVisibility()")
    # The map's box runs from the top bar to the window's foot; the drawer is drawn and the
    # minimap outlines the part in view (and shrinks its outline as + zooms in, or the wait above
    # fails); Hide closes the drawer; the legend is under ?, shown
    # when ? is pressed.
    top, bottom, height, drawer, outlined = open_
    assert top <= 60 and bottom >= height - 2, open_
    assert drawer and outlined, open_
    assert (shut, before, shown) == (False, False, True)


def test_activity_days(tmp_path, monkeypatch):
    """Board activity-days (the UX fork's step 12b, docs/boards/activity-days.html): Activity
    at 1280 with its bars over the last 14 days (A), a bar pressed (B) and the phone (D). The
    timeline is three planted rows through the timeline's own row building
    (`history_sources._event`, `_kept`); the bars are the activity-days reader's count of
    them, held, through its own `count`."""
    import datetime as dt
    import types

    from modules import history_sources as HS
    from modules.readers import activity_days as AD
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    now = time.time()
    rows = [HS._event(now - 3600 * 2, "golden", "Saved config recorded (capture)", ["r2"],
                      who="ana@example.invalid", outcome="ok"),
            HS._event(now - 86400, "receipt", "Deploy · 4 lines", ["r6"],
                      who="ana@example.invalid", outcome="rolled_back"),
            HS._event(now - 86400 * 3, "intent", "Intent: Gi3 description", ["r4"],
                      who="ana@example.invalid")]
    rows += [HS._event(now - 86400 * d - 600 * i, "golden", "Saved config recorded (capture)",
                       ["r2"], who="ana@example.invalid") for d in (4, 6, 9) for i in range(d)]

    def timeline(ref, **kw):
        before = kw.get("before")
        events, people, counts = HS._kept({"planted": {"events": rows}},
                                          {"since": None,
                                           "until": before[0] if before else None},
                                          "", "", set(), False, "", before, None)
        return {"events": events, "errors": [], "unborn": [], "limit": 50,
                "total": len(events), "unreached": [], "more": False, "next": "",
                "people": people, "counts": counts, "identity": HS.identity(events)}
    held = {"lists": {"lab": AD.count({"events": rows}, now)}}
    monkeypatch.setattr("modules.nsot.listref.network_id", lambda name: str(name).lower())
    real = __import__("modules.device_page", fromlist=["_cached"])._cached
    monkeypatch.setattr("modules.device_page._cached",
                        lambda r, n="": (held, HS.iso(now - 120), "") if r == AD.NAME
                        else real(r, n))
    monkeypatch.setattr(HS, "timeline", timeline)
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    ref = types.SimpleNamespace(name="Lab", repo_dir=str(tmp_path / "lab" / "config_repo"),
                                data_dir=str(tmp_path / "lab"),
                                csv_path=str(tmp_path / "lab" / "devices.csv"))
    monkeypatch.setattr("modules.nsot.listref.active", lambda: ref)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda *a, **k: [{"hostname": "r2"}, {"hostname": "r4"},
                                         {"hostname": "r6"}])
    import app as A

    yesterday = dt.date.fromtimestamp(now - 86400).isoformat()
    with browser.Served(A.app) as served:
        _shoot("activity-days", "activity-days.html", lambda w: "/v2/history", served)
        _shoot("activity-days-pressed", None, lambda w: f"/v2/history?on={yesterday}", served,
               widths=((1280, 1.0),))
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(served.url("/v2/history"))
            got = b.js("var bars = document.querySelectorAll('.act-bar'),"
                       " r = [...bars].map(a => a.getBoundingClientRect());"
                       " return [bars.length, Math.min(...r.map(x => x.width)),"
                       " r.every(x => Math.abs(x.top - r[0].top) < 1),"
                       " document.querySelectorAll('.act-bad').length]")
            b.js("document.querySelector('.act-bar[data-day=\"%s\"]').click()" % yesterday)
            b.wait_for("return location.search.indexOf('on=%s') >= 0" % yesterday, 10)
            marked = b.js("return [...document.querySelectorAll('.act-bar.on')]"
                          ".map(a => a.dataset.day)")
    # Fourteen bars in one row, each wide enough to press, one with a red foot; a bar pressed
    # opens the list at its day, and that bar is the one marked.
    assert got[0] == 14 and got[1] >= 24 and got[2] is True and got[3] == 1, got
    assert marked == [yesterday], marked


def test_dhcp_bars(tmp_path, monkeypatch):
    """Board dhcp-bars (the UX fork's step 12c, docs/boards/dhcp-bars.html): DHCP › Subnets as
    a line per subnet with its bar, at 1280 (A), a line opened (B), a full pool and ZTP's no
    pool among them (C) and the phone (D). Fed the lab's Kea answers (tests/fixtures/kea/,
    test_dhcp_v2's `_value`), every subnet Mercury's, and IPv4 subnet 20's pool narrowed to
    one address so its one lease fills it."""
    from tests import browser
    from tests import test_dhcp_v2 as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.dhcp_page._devices", lambda name: {})
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: __import__("modules.reader_job").reader_job
                        .read_cached(name))
    value = T._value()
    value["intent"] = dict(T._s1_intent(), error="")
    value["families"]["dhcp4"]["held"] = {"10": "mercury", "20": "mercury", "255": "mercury"}
    value["families"]["dhcp6"]["held"] = {"10": "mercury", "20": "mercury", "30": "mercury"}
    T._subnet(value, "10.10.20.0/24")["pools"] = ["10.10.20.100-10.10.20.100"]
    T._store(value)
    import app as A

    with browser.Served(A.app) as served:
        _shoot("dhcp-bars", "dhcp-bars.html", lambda w: "/v2/dhcp?list=Lab", served)
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(served.url("/v2/dhcp?list=Lab"))
            got = b.js("var s = [...document.querySelectorAll('.dh-subsum')],"
                       " h = s.map(x => x.getBoundingClientRect().height),"
                       " fills = [...document.querySelectorAll('.dh-bar-fill')]"
                       ".map(r => getComputedStyle(r).fill);"
                       " return [s.length, Math.max(...h), new Set(fills).size,"
                       " document.querySelectorAll('.dh-full').length,"
                       " document.body.textContent.split('Every subnet is Mercury').length - 1,"
                       " [...document.querySelectorAll('.dh-subrow')].filter(d => d.open"
                       " || d.querySelector('.dh-subpanel').checkVisibility()).length]")
            b.js("document.querySelector('.dh-subrow[data-subnet=\"10.10.10.0/24\"] summary')"
                 ".click()")
            opened = b.js("var p = document.querySelector("
                          "'.dh-subrow[data-subnet=\"10.10.10.0/24\"] .dh-subpanel');"
                          " return [p.checkVisibility() && p.getBoundingClientRect().height,"
                          " p.textContent]")
        _shoot("dhcp-bars-opened", None, lambda w: "/v2/dhcp?list=Lab", served,
               act=lambda b: b.js("document.querySelector('.dh-subrow"
                                  "[data-subnet=\"10.10.10.0/24\"] summary').click();"
                                  " return 1"))
    # Six subnets, each one line (a summary no taller than two lines of text with its
    # buttons); two fills only, the accent and full's red, on the one full pool; the holder
    # said once, by the note under the list; a panel closed until its line is pressed, then its pools and times.
    assert got[0] == 6 and got[1] < 60 and got[2] == 2 and got[3] == 1, got
    assert got[4] == 1 and got[5] == 0, got
    assert opened[0] > 60 and "10.10.10.100 – 10.10.10.200" in opened[1] \
        and "365 d" in opened[1], opened


def test_run_grid(tmp_path, monkeypatch):
    """Board run-grid (the UX fork's step 12d, docs/boards/run-grid.html): a run's answers as
    a grid, devices down and commands across, beside the board at 1280 (A) and at 390 (D); then
    against r3 with r9's differing cell opened (B). A run of `show clock` and
    `show ip interface` started through the real route on Show commands' lab (r3's and s3's
    captures, so the clock is alike and the interfaces are not)."""
    from tests import browser
    from tests import test_show_commands as T

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    gen, sc = _f2_reads_lab(tmp_path, monkeypatch)
    try:
        _r, plain = T._run(sc, ["show clock", "show ip interface"])
        import app as A
        with browser.Served(A.app) as served:
            _shoot("run-grid", "run-grid.html", lambda w: plain, served)
            opened = ("document.querySelector('.sc-gdiff .sc-gopen > summary').click();"
                      " return 1")
            _shoot("run-grid-against", None, lambda w: plain + "&against=r3", served,
                   act=lambda b: b.js(opened))
            from tests.browser import Browser
            with Browser() as b:
                b._call("POST", f"/session/{b.session}/window/rect",
                        {"width": 1280, "height": 1000})
                b.go(served.url(plain + "&against=r3"))
                got = b.js("var g = document.querySelector('.sc-grid'),"
                           " card = document.querySelector('#sc-result').getBoundingClientRect(),"
                           " rows = g.querySelectorAll('tbody tr'),"
                           " cell = g.querySelector('.sc-gdiff');"
                           " return [rows.length, g.getBoundingClientRect().right <= card.right"
                           " + 1, getComputedStyle(cell).backgroundColor,"
                           " getComputedStyle(g.querySelector('.sc-gcell:not(.sc-gdiff)'))"
                           ".backgroundColor, cell.querySelector('details').open]")
                b.js(opened)
                shown = b.js("var p = document.querySelector('.sc-gdiff pre');"
                             " return [p.checkVisibility(), p.textContent.length]")
    finally:
        next(gen, None)
    # Two patterns (r3; r9), inside the card; the one differing cell shaded apart from the
    # others and closed until pressed, then its answer shown.
    assert got[0] == 2 and got[1] is True and got[2] != got[3] and got[4] is False, got
    assert shown[0] is True and shown[1] > 100, shown


def test_configuration_stack(monkeypatch, tmp_path):
    """Board configuration-stack (the UX fork's step 12e, docs/boards/configuration-stack.html):
    Configuration › Shared settings as a stack beside the board at 1280 and 390, then the
    network's domain_name opened to who gets it and who overrides it. On the browser layout
    test's lab (r2 and r6), given a network layer (the domain, which both devices' own
    override, and an NTP server), site lab-a and tag blind-lab, as `layers/` files are
    committed; no role layer, so its band says so."""
    import subprocess

    import yaml

    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("modules.device.load_saved_devices",
                        lambda path=None: [dict(L.R2), dict(L.R6)])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.nsot.restore._devices_of", lambda ln: [
        dict(L.R2, _tags=["blind-lab"], _site="lab-a"), dict(L.R6, _site="lab-a")])
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    for name, doc, why in (
            ("network.yml", {"domain_name": "corp.example", "ntp_servers": ["192.0.2.123"]},
             "network: the domain and the NTP server"),
            ("site-lab-a.yml", {"snmp": {"settings": ["location lab-a"]}},
             "site lab-a: its location"),
            ("tag-blind-lab.yml", {"users": [{"name": "lab", "privilege": 15,
                                              "secret_kind": "secret",
                                              "secret_ref": "user_lab_secret"}]},
             "tag blind-lab: the temporary lab account")):
        os.makedirs(os.path.join(lab["repo"], "layers"), exist_ok=True)
        with open(os.path.join(lab["repo"], "layers", name), "w", encoding="utf-8") as fh:
            fh.write(yaml.safe_dump(doc))
        for args in (("add", "--", f"layers/{name}"), ("commit", "-q", "-m", why)):
            subprocess.run(["git", "-C", lab["repo"], *args], check=True, env=env,
                           capture_output=True)
    url = "/v2/intent?list=Lab&layer=network"
    opened = ("var d = [...document.querySelectorAll('.il-reach')].find(x => x.dataset.keep"
              " === 'il-reach-network-domain_name'); d.querySelector('summary').click();"
              " return 1")

    import app as A
    with browser.Served(A.app) as served:
        _shoot("configuration-stack", "configuration-stack.html", lambda w: url, served)
        _shoot("configuration-stack-opened", None, lambda w: url, served,
               act=lambda b: b.js(opened))
        from tests.browser import Browser
        with Browser() as b:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(served.url(url))
            got = b.js("var bands = [...document.querySelectorAll('.il-band')],"
                       " tops = bands.map(x => x.getBoundingClientRect().top),"
                       " who = document.querySelector('.il-who');"
                       " return [bands.map(x => x.dataset.rank), tops.every((t, i) => !i ||"
                       " t > tops[i - 1]), getComputedStyle(bands[4]).borderLeftColor !="
                       " getComputedStyle(bands[0]).borderLeftColor, who.checkVisibility()]")
            b.js(opened)
            shown = b.js("var w = document.querySelector('[data-keep=\"il-reach-network-"
                         "domain_name\"] .il-who'); return [w.checkVisibility(), w.textContent]")
    # Five bands, one under another in merge order, the device's accented apart; a value's
    # reach closed until pressed, then who gets it and who overrides it.
    assert got[0] == ["network", "site", "role", "tag", "device"] and got[1] is True \
        and got[2] is True and got[3] is False, got
    assert shown[0] is True and "Override it:" in shown[1] and "r2 (this device)" in shown[1], \
        shown


#: C1302: the eleven signed-off screens no walk touched, each URL in the browser layout test's
#: world (tests/test_v2_layout_in_a_browser.py `served`), and the boards it is compared with
#: (a board-less screen, update and reapply, is shot alone and compared with its sign-off's
#: words). Each: (shot name, board file or "", page URL, widths). Monitoring › Profile's Propose
#: is shot before the network has a profile (`C1302_BARE`), Coverage's deploy once its management
#: section is committed (`C1302_COMMITTED`), and Profile and Coverage once the network's
#: `_common.j2` is the older shipped one that does not render it (`C1302_STALE`), the state
#: boards C566 A and B draw.
C1302_BARE = (
    ("monitoring-profile-propose", "", "/v2/monitoring/profile?propose=1",
     ((1280, 1.0), (390, 2.0))),
)
C1302_COMMITTED = (
    ("coverage-deploy", "CoverageDeploy.dc.html",
     "/v2/monitoring/apply?list=Lab&scope=templates&device=r6&device=r2",
     ((1440, 1.0), (1280, 1.0), (390, 2.0))),
)
C1302_STALE = (
    ("monitoring-profile", "C566Profile.dc.html", "/v2/monitoring/profile",
     ((1440, 1.0), (1280, 1.0), (390, 2.0))),
    ("coverage", "C566Coverage.dc.html", "/v2/monitoring/coverage",
     ((1440, 1.0), (1280, 1.0), (390, 2.0))),
)
C1302_PAIRS = (
    ("help", "redesign/PersistRunningHelp.dc.html", "/v2/help/deploy",
     ((1440, 1.0), (1280, 1.0))),
    ("help", "", "/v2/help/deploy", ((390, 2.0),)),
    ("update", "", "/v2/update", ((1280, 1.0), (390, 2.0))),
    ("settings-installation", "InstallCards.dc.html", "/v2/settings/installation",
     ((1440, 1.0), (1280, 1.0), (390, 2.0))),
    ("settings-installation-records", "RecordsDbCard.dc.html", "/v2/settings/installation",
     ((1440, 1.0),)),
    ("settings-installation-diagnostics", "InstallTabs.dc.html",
     "/v2/settings/installation?tab=diagnostics", ((1440, 1.0), (1280, 1.0))),
    ("settings-installation-access", "", "/v2/settings/installation?tab=access",
     ((1280, 1.0),)),
    ("settings-installation-platforms", "", "/v2/settings/installation?tab=platforms",
     ((1280, 1.0),)),
    ("settings-installation-console", "", "/v2/settings/installation?tab=console",
     ((1280, 1.0), (390, 2.0))),
    ("reapply", "", "/v2/history/reapply?list=Lab&tag=baseline/20261001T000000Z",
     ((1280, 1.0), (390, 2.0))),
)


def test_unchecked_screens(tmp_path, monkeypatch):
    """C1302: the eleven screens `tests/test_board_fidelity.UNCHECKED` named, each beside its
    boards (`C1302_PAIRS`), on the browser layout test's world (test_profile_apply's lab:
    r2's real configuration and r6; the readers' stores it seeds; Coverage's held grid), with
    the Re-apply page's plan tests/test_reapply_v2.py's (one device of each state)."""
    from tests import browser
    from tests import test_profile_apply as P
    from tests import test_reapply_v2 as RA
    from tests import test_v2_layout_in_a_browser as L

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = P.lab.__wrapped__(monkeypatch, tmp_path)
    monkeypatch.setattr("routes.golden.restore_plan",
                        lambda *a, **k: json.loads(json.dumps(RA.PLAN)))
    RA._restores(monkeypatch)
    world = L.served.__wrapped__(None, lab_, monkeypatch, tmp_path)
    served, _b = next(world)
    settled = "window.Alpine && !document.querySelector('.htmx-request')"

    def shoot(pairs):
        for url in sorted({u for _n, _f, u, _w in pairs}):
            got = lab_["client"].get(url)
            assert got.status_code == 200, (url, got.get_data(as_text=True)[:300])
        for name, board, url, widths in pairs:
            _shoot(name, board, lambda w, u=url: u, served, widths=widths, settled=settled)

    try:
        from tests import coverage_held
        from tests import test_profile_reaches_the_program as PR
        shoot(C1302_BARE + C1302_PAIRS)
        PR._propose_management(lab_)
        coverage_held.read(monkeypatch, "Lab")
        shoot(C1302_COMMITTED)
        PR._stale_common(lab_)
        coverage_held.read(monkeypatch, "Lab")
        drawn = lab_["client"].get("/v2/monitoring/profile").get_data(as_text=True)
        assert ": not rendered" in drawn, \
            "the shot's data draws the section the template drops, as boards C566 A and B do"
        shoot(C1302_STALE)
    finally:
        world.close()


def test_monitoring_dashboards(tmp_path, monkeypatch):
    """C1302: Monitoring's Dashboards (monitoring.html) beside the Services mockups'
    MonitoringCharts, and r3's Monitoring tab beside DeviceMonitoring and PhoneDeviceMonitoring,
    on test_device_v2's lab: its fake Grafana serving the captured search and models, the real
    dashboards reader's store; the fleet role's real dashboard `rcn-lab-overview` set as Lab's
    own, the device role's `nmas-device` (CLAUDE.md, "Standing facts")."""
    from tests import browser
    from tests import test_device_v2 as D

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = next(D.lab_setup(tmp_path, monkeypatch))
    # The device role first: own_fleet copies the group's settings into Lab's own, so the
    # device dashboard set after it would be the installation's, under Lab's older copy.
    D._with_nmas_device(lab_)
    D.own_fleet(lab_, "rcn-lab-overview")
    D.hold_checks()     # the device-folds reader's checks of nmas-device: which panels apply
    fleet = "/v2/monitoring?list=Lab"
    tab = "/v2/device/r3?tab=monitoring&list=Lab"
    _r, html = D._get(lab_, fleet)
    assert "/v2/monitoring/panel/rcn-lab-overview/" in html, \
        "the shot's data draws the fleet dashboard's panels, as MonitoringCharts does"
    _r, html = D._get(lab_, "/v2/device/r3/monitoring?list=Lab")
    import re
    drawn_uid = re.search(r'<div class="monitoring" id="monitoring" hx-get="[^"]*[?&]dashboard='
                          r'([\w-]+)', html)
    assert drawn_uid and drawn_uid.group(1) == "nmas-device", \
        "the device tab draws this lab's device dashboard, nmas-device (CLAUDE.md's roles)"
    import app as A
    drawn = ("window.Alpine && !document.querySelector('.htmx-request')"
             " && !document.querySelector('.panel-wait')")
    with browser.Served(A.app) as served:
        _shoot("monitoring", "redesign/MonitoringCharts.dc.html", lambda w: fleet, served,
               widths=((1440, 1.0), (1280, 1.0)), settled=drawn)
        _shoot("monitoring", "", lambda w: fleet, served, widths=((390, 2.0),), settled=drawn)
        _shoot("tab-monitoring", "redesign/DeviceMonitoring.dc.html", lambda w: tab, served,
               widths=((1440, 1.0), (1280, 1.0)), settled=drawn)
        _shoot("tab-monitoring", "redesign/PhoneDeviceMonitoring.dc.html", lambda w: tab,
               served, widths=((390, 2.0),), settled=drawn)


def test_tab_netbox_and_neighbours(tmp_path, monkeypatch):
    """C1302: r3's NetBox tab beside the Services mockups' DeviceNetBox (and PhoneNetBox's
    layout at 390), on tests/test_device_netbox.py's world (NetBox's real records of r3 and r6,
    captured read-only, the provenance writers' records, the netbox-lag reader's read); and
    r3's Neighbours tab beside Device (the device tabs as approved), on tests/test_neighbours.py's
    world (the lab's real captured Prometheus answers, the adjacencies reader's read)."""
    from tests import browser
    from tests import test_device_netbox as NB
    from tests import test_neighbours as NE
    from tests import test_profile_apply as P

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    lab_ = P.lab.__wrapped__(monkeypatch, tmp_path)
    NB.records.__wrapped__(tmp_path, monkeypatch, None)
    fake = NB.nb.__wrapped__(monkeypatch)
    nb = next(fake)
    page = NB.page.__wrapped__(lab_, nb, monkeypatch)
    _r, html = page("/v2/device/r3/netbox")
    assert "10.255.1.13/32" in html, "the shot's data draws r3's record, as DeviceNetBox does"
    import app as A
    try:
        with browser.Served(A.app) as served:
            _shoot("tab-netbox", "redesign/DeviceNetBox.dc.html",
                   lambda w: "/v2/device/r3?tab=netbox", served,
                   widths=((1440, 1.0), (1280, 1.0)))
            _shoot("tab-netbox", "redesign/PhoneNetBox.dc.html",
                   lambda w: "/v2/device/r3?tab=netbox", served, widths=((390, 2.0),))
    finally:
        next(fake, None)
    near = NE.page.__wrapped__(lab_, monkeypatch, None)
    _r, html = near("/v2/device/r3/neighbours")
    assert '<h3 class="nb-proto">OSPF</h3>' in html, \
        "the shot's data draws r3's adjacencies by protocol"
    with browser.Served(A.app) as served:
        _shoot("tab-neighbours", "redesign/Device.dc.html",
               lambda w: "/v2/device/r3?tab=neighbours", served,
               widths=((1440, 1.0), (1280, 1.0), (390, 2.0)))




def test_heartbeat_tab(tmp_path, monkeypatch, reader_stores_in_tmp):
    """C1528: board heartbeat-tab (docs/boards/heartbeat-tab.html, copied into NMAS_BOARDS_DIR;
    artboards A to C) beside Monitoring › Heartbeat in tests/test_heartbeat_remeasure.py's world
    (s3's captured arrivals and restart, s9 told to heartbeat with no rule), the heartbeat-plan
    reader run once as its schedule would: at 1280, dark, and at 390."""
    from tests import browser
    from tests.test_heartbeat_remeasure import _held, heartbeat_world

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    heartbeat_world(monkeypatch, tmp_path)
    _held()
    import app as A_
    with browser.Served(A_.app) as served:
        _f1_walk(served, "heartbeat-tab", "/v2/monitoring/heartbeat", ((1280, 1.0),),
                 boards=("heartbeat-tab.html",))
        _f1_walk(served, "heartbeat-tab-dark", "/v2/monitoring/heartbeat", ((1280, 1.0),),
                 dark=True)
        _f1_walk(served, "heartbeat-tab-phone", "/v2/monitoring/heartbeat", ((390, 2.0),))


def test_rekey_card(lab, monkeypatch):                 # noqa: F811 (Save's lab)
    """C942: board rekey (docs/boards/rekey.html, copied into NMAS_BOARDS_DIR; artboards A to E)
    beside the re-key card on r2's page in Save's lab: r2 kept with one real RSA key, answering
    now with another (the key read replaced at `connection.read_host_key`, as
    tests/test_rekey_v2.py does), the page opened with `?op=rekey` as the Needs attention row
    opens it: at 1280, dark, and at 390."""
    import paramiko
    from modules import host_keys as HK
    from tests import browser

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    keys = [paramiko.RSAKey.generate(2048) for _ in range(2)]
    now = HK.offered(keys[1])
    monkeypatch.setattr("modules.connection.read_host_key", lambda ip, **kw: dict(now))
    HK.check("203.0.113.12", keys[0], owner="test:first-contact")
    import app as A_
    path = "/v2/device/r2?op=rekey&list=Lab"
    drawn = (("", "", "!!document.querySelector('#device-op .op-confirm')"),)
    with browser.Served(A_.app) as served:
        _f1_walk(served, "rekey", path, ((1280, 1.0),), boards=("rekey.html",), states=drawn)
        _f1_walk(served, "rekey-dark", path, ((1280, 1.0),), states=drawn, dark=True)
        _f1_walk(served, "rekey-phone", path, ((390, 2.0),), states=drawn)


def test_read_account_card(tmp_path, monkeypatch):
    """C3533: board R (docs/boards/read-account.html, copied into NMAS_BOARDS_DIR; frames R1 to
    R11) beside Credentials › Profiles' Read-only account on the devices card, on
    tests/test_read_account_fleet.py's lab (Default's read-only account set by a person, r2's
    intent without it, the coverage reader's value held): the coverage at rest (R1), then Add
    the read-only account… pressed and its picker drawn in place (R2); at 1280, dark, and at
    390."""
    from tests import browser
    from tests import test_read_account_fleet as RAF

    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    RAF.lab.__wrapped__(monkeypatch, tmp_path)
    import app as A_
    path = "/v2/credentials/profiles?list=Lab"
    drawn = (("", "", "!!document.querySelector('#ra-cov')"),
             ("add", "document.querySelector('#ra-cov a[data-op=credentials]').click()",
              "!!document.querySelector('#ra-op form[data-ra-add-form]')"))
    with browser.Served(A_.app) as served:
        _f1_walk(served, "read-account-card", path, ((1280, 1.0),),
                 boards=("read-account.html",), states=drawn)
        _f1_walk(served, "read-account-card-dark", path, ((1280, 1.0),), states=drawn,
                 dark=True)
        _f1_walk(served, "read-account-card-phone", path, ((390, 2.0),), states=drawn)
