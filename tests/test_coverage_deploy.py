"""Coverage's combined deploy (artboard A2, signed off 2026-10-02; Coverage's third step).

One program per device: every template it is missing, the monitoring profile's lines AND the
IP SLA probes committed to its intent, sent only where the device lacks them; nothing else in
its intent. A configured template whose data is not arriving is never part of it, and is named
with where its cause is looked for.

On test_profile_apply's lab: r2's REAL golden and intent, and r6 in its real shape (r2's with
every `snmp` line and both discovery flags removed). Here r6's golden also loses its IP SLA
operation, which its committed intent keeps: a probe committed and not yet sent. r2's SNMP is
made to fail with the real reader capture's one edit (tests/test_coverage_reporting.py).
"""

import html as html_mod
import json
import re

import pytest

from tests.test_coverage_grid import _box, _cell, _table, r2_snmp_down  # noqa: F401
from tests.test_coverage_reporting import read  # noqa: F401 (the fixture)
from tests.test_declared_effects import _starts
from tests.test_profile_apply import _commit_proposal, lab  # noqa: F401 (the fixture)
from tests import coverage_held, deploy_core
from tests.fake_clock import patch_product_clock

# Coverage draws the coverage reader's held grid, read into the test's own store (C3166).
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")


def _strip_ip_sla(text: str) -> str:
    """The config without its IP SLA operations and schedules (each `ip sla N` stanza)."""
    out, inside = [], False
    for line in text.splitlines():
        if re.match(r"^ip sla \d+\s*$", line):
            inside = True
            continue
        if inside and line.startswith(" "):
            continue
        inside = False
        if line.startswith("ip sla schedule "):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


@pytest.fixture
def r6_probe_unsent(lab):
    """r6's golden without its IP SLA operation; its committed intent keeps it."""
    from modules.nsot import hostvars
    from modules.nsot.repo import GoldenItem, save_golden
    assert re.search(r"^ip sla 1$", lab["r6"], re.M), "the fixture's r6 runs ip sla 1 (r2's)"
    text = _strip_ip_sla(lab["r6"])
    assert "ip sla" not in text
    save_golden("Lab", [GoldenItem("r6", text, "203.0.113.16", platform="cisco_iosxe")],
                source="onboarding", actor="t", baseline=False)
    assert [o["id"] for o in hostvars.read_committed(lab["repo"], "r6")["ip_sla"]] == ["1"]
    _commit_proposal()
    return text


def _plan(lab, scope, devices=("r6",)):
    body = deploy_core.post_plan(json={"devices": list(devices), "scope": scope,
                                                    "list_name": "Lab"}).get_json()
    return body


def _sent(d):
    return [c.strip() for c in d["commands"] if c.strip() != "exit"]


class TestOneProgram:
    def test_the_profiles_lines_and_the_committed_probe_in_one_program(self, lab, r6_probe_unsent):
        body = _plan(lab, "templates")
        (d,) = body["devices"]
        assert not d.get("refused"), d.get("refused")
        sent = _sent(d)
        assert any(c.startswith("snmp-server") for c in sent), sent
        assert "lldp run" in sent
        assert "ip sla 1" in sent and any(c.startswith("ip sla schedule 1 ") for c in sent), sent
        # Nothing but the templates: SNMP, the discovery flags, IP SLA.
        assert all(c.startswith(("snmp", "ip sla", "icmp-echo", "frequency", "threshold",
                                 "timeout", "tag", "lldp run", "cdp run"))
                   for c in sent), sent
        assert set(d["profile_scope"]["by_section"]) >= {"snmp", "ip_sla"}

    def test_the_profile_alone_still_holds_the_probe_back(self, lab, r6_probe_unsent):
        """The control by an independent path: the profile's own scope, unchanged, does not
        send the probe; the combined one does."""
        (d,) = _plan(lab, "profile")["devices"]
        assert "ip sla 1" not in _sent(d)
        assert "ip sla 1" in [r["line"].strip() for r in d["profile_scope"]["held_back"]]

    def test_the_devices_other_intent_is_held_back(self, lab, r6_probe_unsent):
        from modules.nsot import hostvars
        from modules.nsot.repo import save_host_vars
        r6 = hostvars.read_committed(lab["repo"], "r6")
        r6["ntp_servers"] = list(r6.get("ntp_servers") or []) + ["192.0.2.99"]
        hostvars.write_committed(lab["repo"], r6)
        assert save_host_vars("Lab", ["r6"], actor="t", source="extraction")["ok"]
        (d,) = _plan(lab, "templates")["devices"]
        assert not any("192.0.2.99" in c for c in d["commands"])
        assert "ntp server 192.0.2.99" in [r["line"].strip() for r in d["profile_scope"]["held_back"]]

    def test_the_apply_holds_the_confirmed_scope(self, lab, r6_probe_unsent, monkeypatch):
        """The seam: the combined plan's hash is accepted by an apply in the same scope and
        refused by the profile's, whose program differs by the probe, with nothing sent."""
        import routes.deploy as rd
        (d,) = _plan(lab, "templates")["devices"]
        conf = {"confirmations": {"r6": d["capture_hash"]},
                "command_hashes": {"r6": d["command_hash"]}, "list_name": "Lab"}
        reached = []

        def spy(entry, list_name, rows, authorise, **kw):
            reached.append(kw.get("scope", ""))
            return {"device": entry["artifact"].device, "outcome": "deployed"}
        monkeypatch.setattr(rd, "_deploy_one", spy)
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        monkeypatch.setattr(rd, "_write_receipts", lambda *a, **k: {})
        deploy_core.post_apply(json=dict(conf, scope="profile"))
        assert reached == [], "the profile's program is not the one confirmed"
        deploy_core.post_apply(json=dict(conf, scope="templates"))
        assert reached == ["templates"]


class TestOneChangeRolledBackAsOne:
    """A2: the first device that fails stops the rest, and every sent line is read back, a
    line not read back rolling the program back as one (every other scope stops after the
    list's limit of failed devices, C10)."""

    def _conf(self, lab):
        (d,) = _plan(lab, "templates")["devices"]
        return {"confirmations": {"r6": d["capture_hash"]},
                "command_hashes": {"r6": d["command_hash"]}, "list_name": "Lab"}

    def test_the_apply_stops_at_the_first_failure_one_device_at_a_time(self, lab, monkeypatch,
                                                                      r6_probe_unsent):
        import routes.deploy as rd
        seen = []

        def run_batch(plan, one, breaker=None, sequential=False, list_name=""):
            seen.append((breaker.limit, sequential, list_name))
            return {"results": [], "by_outcome": {}, "deployed": [], "breaker_tripped": False,
                    "breaker_reason": "", "total": 0, "workers": 1}
        monkeypatch.setattr("modules.nsot.deploy.run_batch", run_batch)
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        monkeypatch.setattr(rd, "_write_receipts", lambda *a, **k: {})
        deploy_core.post_apply(json=dict(self._conf(lab), scope="templates"))
        assert seen == [(1, True, "Lab")], "the batch carries its list (P.8)"
        (p,) = _plan(lab, "profile")["devices"]
        deploy_core.post_apply(json={
            "confirmations": {"r6": p["capture_hash"]}, "command_hashes": {"r6": p["command_hash"]},
            "list_name": "Lab", "scope": "profile"})
        assert seen[-1][0] == 2 and seen[-1][1] is False, "every other scope: the list's limit"
        assert seen[-1][2] == "Lab"

    def test_the_device_path_reads_every_line_back(self, lab, monkeypatch, r6_probe_unsent):
        import routes.deploy as rd
        caught = []

        class Runner:
            def __init__(self, ctx):
                caught.append(ctx)

            def run(self):
                raise RuntimeError("stopped here: the test reads the context only")
        monkeypatch.setattr("modules.pipeline.PipelineRunner", Runner)
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        monkeypatch.setattr(rd, "_write_receipts", lambda *a, **k: {})
        deploy_core.post_apply(json=dict(self._conf(lab), scope="templates"))
        assert caught and caught[-1].read_back_all is True


class TestCoverageOffersIt:
    def test_a_probe_committed_and_not_sent_is_missing_and_supplied(self, lab, monkeypatch,
                                                                     r6_probe_unsent):
        started = _starts(monkeypatch)
        html = _table(lab, monkeypatch)
        cell = _cell(html, "r6", "IP SLA")
        assert 'data-state="gap"' in cell
        assert "missing — 1 probe committed to its intent, not yet sent" in html_mod.unescape(cell)
        # SNMP and IP SLA: LLDP reads unknown in Coverage (IOS-XE's default is not measured).
        assert 'data-missing="2"' in _box(html, "r6")
        assert started == [], "drawing it started a deploy"

    def test_the_form_asks_for_the_combined_deploy(self, lab, monkeypatch, r6_probe_unsent):
        started = _starts(monkeypatch)
        html = _table(lab, monkeypatch)
        form = re.search(r'<form method="get" action="/v2/monitoring/apply"[^>]*>(.*?)</form>',
                         html, re.S)
        assert form and '<input type="hidden" name="scope" value="templates">' in form.group(1)
        assert started == [], "drawing it started a deploy"


def _page(lab, monkeypatch, report, devices=("r6", "r2")):
    from modules.nsot import listref
    from tests.test_coverage_page import R2, R6
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(R2), dict(R6)])
    patch_product_clock(monkeypatch, now=lambda: report["read_at"])
    monkeypatch.setattr("modules.device_page._cached", lambda name, *_l: (report, "", ""))
    q = "&".join(f"device={d}" for d in devices)
    r = lab["client"].get(f"/v2/monitoring/apply?list=Lab&scope=templates&{q}")
    return r, _drawn(lab, r.get_data(as_text=True))


def _drawn(lab, page):
    """The page as the person sees it once its preview region has planned (C3166: the page
    draws at once; tests/starting_slot.py), the region's request sent as the page sends it."""
    from tests import starting_slot
    if starting_slot.slot(page, starting_slot.APPLY) is None:
        return page
    asked = lab["client"].get(starting_slot.url(page, starting_slot.APPLY))
    assert asked.status_code == 200, asked.get_data(as_text=True)[:600]
    return starting_slot.swap(page, asked.get_data(as_text=True), starting_slot.APPLY)


class TestThePage:
    def test_the_page_draws_at_once_and_its_heading_counts_after(
            self, lab, monkeypatch, r6_probe_unsent, r2_snmp_down):
        """C3166: the page plans nothing: it draws its heading without a count over the
        starting region, whose answer (once the page has drawn) carries the heading again,
        out of band, counting the devices with something to send."""
        from modules.nsot import listref
        from tests import starting_slot
        from tests.test_coverage_page import R2, R6
        monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        monkeypatch.setattr("modules.device.load_saved_devices",
                            lambda *a, **k: [dict(R2), dict(R6)])
        patch_product_clock(monkeypatch, now=lambda: r2_snmp_down["read_at"])
        monkeypatch.setattr("modules.device_page._cached",
                            lambda name, *_l: (r2_snmp_down, "", ""))
        from routes import deploy
        planned, real = [], deploy.plan_devices

        def counted(*a, **k):
            planned.append(list(a[1]))
            return real(*a, **k)
        monkeypatch.setattr(deploy, "plan_devices", counted)
        r = lab["client"].get("/v2/monitoring/apply?list=Lab&scope=templates&device=r6"
                              "&device=r2")
        page = html_mod.unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and planned == [] and 'id="apply-r6"' not in page
        assert '<h1 id="cdep-title">Deploy missing templates <' in page
        assert "Planning one program for each of the 2 devices chosen" in page
        url = starting_slot.url(page, starting_slot.APPLY)
        assert url.startswith("/v2/monitoring/apply/preview?") and "scope=templates" in url
        region = html_mod.unescape(lab["client"].get(url).get_data(as_text=True))
        assert planned == [["r6", "r2"]], planned
        assert '<h1 id="cdep-title" hx-swap-oob="true">Deploy missing templates to 1 device ' \
            in region and 'id="apply-r6"' in region

    def test_drawn_as_the_board(self, lab, monkeypatch, r6_probe_unsent, r2_snmp_down):
        started = _starts(monkeypatch)
        r, page = _page(lab, monkeypatch, r2_snmp_down)
        assert r.status_code == 200, page[:400]
        assert "Content-Security-Policy" in r.headers
        text = html_mod.unescape(page)
        # r6 sends; r2 has everything, its SNMP not reporting. The heading's count is the
        # plan's, carried by the region's answer out of band (C3166).
        assert 'hx-swap-oob="true">Deploy missing templates to 1 device ' in text
        card = re.search(r'<section class="card cdep-device" id="apply-r6">(.*?)</section>',
                         text, re.S)
        assert card, "r6's card"
        assert "1. r6</strong>" in card.group(1)
        assert "· one program: SNMP, LLDP, IP SLA</span>" in card.group(1)
        prog = re.sub(r"<[^>]+>", "", re.search(r'<pre class="apply-program"[^>]*>(.*?)</pre>',
                                                card.group(1), re.S).group(1))
        assert "ip sla 1" in prog.splitlines() and any(l.startswith("snmp-server")
                                                        for l in prog.splitlines())
        assert '<span class="op-idle">Leave out</span>' in card.group(1)
        assert ">Earlier</button>" not in card.group(1) and ">Later</button>" not in card.group(1)
        assert "Checks:" in card.group(1)
        # What verify does here, from the rule that decides it (`verify_note`, read_back_all).
        assert ("and every line sent is read back, a line that did not land rolling this "
                "device's program back as one") in card.group(1)
        # r2: nothing to send, its SNMP not reporting named with where to diagnose it.
        idle = re.search(r'<li id="apply-r2">(.*?)</li>', text, re.S).group(1)
        assert "SNMP is not reporting" in idle
        assert 'href="/v2/device/r2?tab=monitoring&list=Lab">diagnose it on r2</a>' in idle
        # The bound statement, Back and the one confirm in the board's words.
        assert "Bound to these programs: if a device or a template changes before you confirm" in text
        assert '<a class="btn" href="/v2/monitoring/coverage?list=Lab">Back</a>' in text
        assert ">Deploy to 1 device, in this order</span>" in text
        from tests.v2_confirm import confirm_body
        body = confirm_body(page)
        assert body["scope"] == "templates" and body["order"] == ["r6"]
        assert started == [], "drawing it started a deploy"

    def test_a_not_reporting_template_on_a_device_that_sends_is_named_on_its_card(
            self, lab, monkeypatch, r6_probe_unsent, read):
        """r6 sends its missing templates; its configured telemetry (r2's, in r6's real
        shape), its stream stopped, is named on its card and never part of the program. (Its
        syslog cannot be judged without a heartbeat: unproven, never not reporting.)"""
        started = _starts(monkeypatch)
        from tests.test_coverage_reporting import _capture
        cap = _capture()
        # r6's telemetry stopped arriving 40 minutes before the capture (the one edit).
        stopped = 0
        for r in cap["telemetry"]["data"]["result"]:
            if r["metric"].get("source") == "r6":
                if "values" in r:
                    r["values"] = [v for v in r["values"] if v[0] <= cap["captured_at"] - 2400]
                else:
                    r["value"][1] = str(cap["captured_at"] - 2400)
                stopped += 1
        assert stopped, "the capture holds r6's telemetry"
        value, _p, _l = read(cap)
        _r, page = _page(lab, monkeypatch, value, devices=("r6",))
        text = html_mod.unescape(page)
        card = re.search(r'<section class="card cdep-device" id="apply-r6">(.*?)</section>',
                         text, re.S).group(1)
        assert "Telemetry is not reporting" in card
        assert "not part of this deploy, it is configured" in card
        assert 'href="/v2/device/r6?tab=' in card and ">Diagnose it on r6</a>" in card
        prog = re.sub(r"<[^>]+>", "", re.search(r'<pre class="apply-program"[^>]*>(.*?)</pre>',
                                                card, re.S).group(1))
        assert not any(l.startswith("telemetry") for l in prog.splitlines())
        assert started == [], "drawing it started a deploy"

    def test_moving_a_device_plans_again_in_the_new_order(self, lab, monkeypatch, r6_probe_unsent,
                                                          r2_snmp_down):
        started = _starts(monkeypatch)
        r, page = _page(lab, monkeypatch, r2_snmp_down)
        r = lab["client"].get("/v2/monitoring/apply/preview?list=Lab&scope=templates&device=r6"
                              "&device=r2&drop=r6")
        part = r.get_data(as_text=True)
        assert r.status_code == 200 and 'id="apply-r6"' not in part
        assert "Nothing to deploy" in html_mod.unescape(part) or 'id="apply-r2"' in part
        assert started == [], "drawing it started a deploy"


class TestTheProfileRowsDeploy:
    """C4471's slice 2 (board recommended-configs-2): a profile section some devices lack has
    Deploy to the N missing it… on Monitoring › Profile, opening this page with exactly those
    devices; its confirm deploys them."""

    def _rows(self, lab, monkeypatch, report):
        _page(lab, monkeypatch, report)          # the lab's reads, as the page's own tests set
        coverage_held.read(monkeypatch, "Lab")   # Profile's counts are its held grid (C4554)
        return lab["client"].get("/v2/monitoring/profile/rows").get_data(as_text=True)

    def test_a_section_s_press_deploys_exactly_the_devices_missing_it(
            self, lab, monkeypatch, r6_probe_unsent, r2_snmp_down):
        from tests.v2_confirm import confirm_body, post_confirm
        rows = self._rows(lab, monkeypatch, r2_snmp_down)
        row = re.search(r'<tr data-section="snmp">.*?</tr>', rows, re.S)
        assert row, rows[:800]
        link = re.search(r'href="(/v2/monitoring/apply\?[^"]*)"[^>]*>Deploy to ([^<]*)</a>',
                         row.group(0))
        assert link, row.group(0)
        assert link.group(2) == "r6…", "r6 alone lacks the SNMP section (its real shape)"
        held = [m.group(0) for m in re.finditer(r'<tr data-section="[a-z_]+">.*?</tr>', rows,
                                                re.S) if "lack" not in m.group(0)]
        assert held, "floor: a section every device holds"
        assert not [r for r in held if "Deploy to" in r], \
            "no press where every device holds the section: " + str(held)
        page = _drawn(lab, lab["client"].get(html_mod.unescape(link.group(1))).get_data(
            as_text=True))
        seen = {}
        monkeypatch.setattr("modules.deploy_job.start",
                            lambda *a, **k: seen.update(devices=list(a[1]), **k) or "job1")
        r = post_confirm(lab["client"], "/v2/monitoring/apply/confirm", confirm_body(page))
        assert r.status_code == 202, r.get_data(as_text=True)[:400]
        assert seen["devices"] == ["r6"] and seen["scope"] == "templates", seen


class TestTheConfirm:
    def test_the_confirm_hands_the_combined_scope_to_the_job(self, lab, monkeypatch):
        seen = {}
        monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
        monkeypatch.setattr("modules.deploy_job.start", lambda *a, **k: seen.update(k) or "job1")
        from tests.v2_confirm import post_confirm
        r = post_confirm(lab["client"], "/v2/monitoring/apply/confirm", {
            "list": "Lab", "scope": "templates", "order": ["r6"],
            "confirmations": {"r6": "x"}, "command_hashes": {"r6": "y"}})
        assert r.status_code == 202 and seen["scope"] == "templates"

    def test_a_device_sent_whose_verify_did_not_pass_is_never_drawn_done(
            self, lab, monkeypatch, r6_probe_unsent, r2_snmp_down):
        """C394: sent, and verify did not pass without raising (here, intent unmet): the
        heading reads partly done and the device's own step says so, never the done green.
        The result is built by the real code from the device's result (receipts.rows_for,
        operation_result); only the device step is a spy."""
        import routes.deploy as rd
        from modules.nsot import capture_job

        def spy(entry, list_name, rows, authorise, **kw):
            return {"device": entry["artifact"].device, "outcome": "deployed", "commands": ["x"],
                    "verify": {"ok": False, "issues": [], "unreadable": [],
                               "intent_unmet": ["ospf: declared by intent and not up"]}}
        monkeypatch.setattr(rd, "_deploy_one", spy)
        monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
        _r, page = _page(lab, monkeypatch, r2_snmp_down)
        from tests.v2_confirm import confirm_body, job_of, job_url, post_confirm
        r = post_confirm(lab["client"], "/v2/monitoring/apply/confirm", confirm_body(page))
        out = {"job": job_of(r), "url": job_url(job_of(r))}
        assert capture_job.wait(out["job"], 20)
        frag = lab["client"].get(out["url"]).get_data(as_text=True)
        step = re.search(r'<li class="run-row run-row-([a-z_]+)" data-row="r6">.*?'
                         r'<span class="run-(?:wait|detail)">([^<]*)<', frag, re.S)
        assert step, frag[:600]
        assert step.group(1) == "partial", step.group(0)
        assert "and its verify did not pass" in step.group(2)
        assert "Partly done" in frag

    def test_the_job_names_what_it_is(self):
        from modules import deploy_job
        assert deploy_job.KINDS["templates"] == "monitoring templates deploy"


def test_a_real_browser_deploys_from_coverage_s_own_button(lab, monkeypatch, r6_probe_unsent,
                                                           r2_snmp_down):
    """The whole way, clicked (C385: every opener is clicked where it sits): Coverage's
    "Deploy missing templates…" opens the combined deploy for the ticked device, and its
    confirm runs the batch in this scope, the device step a spy (no device is contacted)."""
    import time

    import routes.deploy as rd
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from modules.nsot import listref
    from tests.test_coverage_page import R2, R6
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(R2), dict(R6)])
    monkeypatch.setattr("modules.device_page._cached", lambda name, *_l: (r2_snmp_down, "", ""))
    reached = []

    def spy(entry, list_name, rows, authorise, **kw):
        reached.append((entry["artifact"].device, kw.get("scope", "")))
        return {"device": entry["artifact"].device, "outcome": "deployed", "commands": ["x"]}
    monkeypatch.setattr(rd, "_deploy_one", spy)
    monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
    coverage_held.read(monkeypatch, "Lab")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/monitoring/coverage"))
            b.wait_for("return window.Alpine && document.querySelector('#cov-r6')", 15)
            b.wait_for("var bar=document.querySelector('#cov-bar'); return bar && !bar.hidden")
            b.js("Array.prototype.filter.call(document.querySelectorAll('#cov-bar button'), "
                 "function (x) { return /Deploy missing templates/.test(x.textContent); })[0]"
                 ".click();")
            b.wait_for("return /^Deploy missing templates to 1 device/.test("
                       "(document.querySelector('h1') || {}).textContent || '')", 15)
            assert b.js("return document.querySelector('#apply-r6 .cdep-hd').textContent"
                        ".replace(/\\s+/g, ' ')").strip().startswith("1. r6 · one program: SNMP, LLDP, IP SLA")
            b.wait_for("var c=document.querySelector('#apply-confirm');"
                       "return window.Alpine && c && !c.disabled && !document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')")
            b.click("#apply-confirm")
            text = ""
            for _ in range(40):
                text = b.wait_for("var j=document.querySelector('#apply-job');"
                                  "return j && j.textContent")
                if re.search(r"of \d+ devices? deployed", text):
                    break
                b.js("var x=document.querySelector('#apply-job button'); if (x) x.click(); return 1")
                time.sleep(0.25)
            assert "1 of 1 device deployed" in text, text
            assert reached == [("r6", "templates")]
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


#: Whether the element with the id given is drawn at all (C883: `hidden` was set on the running
#: note and `.notice`'s display drew it anyway, so reading `.hidden` passed over the bug).
_DRAWN = ("var n=document.getElementById(arguments[0]);"
          "return !!n && getComputedStyle(n).display !== 'none' && n.getClientRects().length > 0")

#: Each page with Earlier and Later: (scope, how r2 is made to send too, the rollout's names).
ROLLOUT_PAGES = {
    "templates": (_strip_ip_sla, "return Array.prototype.map.call(document.querySelectorAll("
                  "'.cdep-device .cdep-hd strong'), function (x) { return x.textContent"
                  ".replace(/^\\d+\\.\\s*/, ''); })"),
    # The profile Apply shares the route, the client and the buttons' markup; this lab gives it
    # one device with a program (r2 reads "has every line" under the profile scope however its
    # golden is edited), so its lock is clicked in its own test below.
}


@pytest.mark.parametrize("scope", sorted(ROLLOUT_PAGES))
def test_a_real_browser_pages_earlier_and_later_while_a_job_runs(lab, monkeypatch, scope,
                                                                r6_probe_unsent, r2_snmp_down):
    """The operator, 2026-10-09 (the Coverage walk): while a deploy was running, Earlier and
    Later did nothing. Two devices, the batch confirmed and held running (its first device's
    step waits), then Earlier and Later clicked on the page as it stands."""
    import threading
    import time

    import routes.deploy as rd
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from modules.nsot import listref
    from tests.test_coverage_page import R2, R6
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(R2), dict(R6)])
    monkeypatch.setattr("modules.device_page._cached", lambda name, *_l: (r2_snmp_down, "", ""))
    # r2 sends too: its golden loses what this scope supplies and its intent keeps.
    from modules.nsot.repo import GoldenItem, save_golden
    edit, order = ROLLOUT_PAGES[scope]
    saved = save_golden("Lab", [GoldenItem("r2", edit(lab["captured"]), "203.0.113.12",
                                           platform="cisco_iosxe")],
                        source="onboarding", actor="t", baseline=False,
                        acknowledge_structural_change={"r2": "the test's edit: r2 lacks it"})
    assert saved.get("ok") and "r2" in (saved.get("changed") or []), saved
    running, release = threading.Event(), threading.Event()

    def spy(entry, list_name, rows, authorise, **kw):
        running.set()
        release.wait(30)
        return {"device": entry["artifact"].device, "outcome": "deployed", "commands": ["x"]}
    monkeypatch.setattr(rd, "_deploy_one", spy)
    monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
    # The host's re-plan took 3 to 6 s while a job planned (C602): slowed here so the wait is
    # seen, never assumed instant.
    real_plan = rd.plan_devices

    def slow_plan(*a, **k):
        time.sleep(1.5)
        return real_plan(*a, **k)
    monkeypatch.setattr(rd, "plan_devices", slow_plan)
    seen = ("window.__seen = []; document.body.addEventListener('htmx:beforeRequest',"
            "function (e) { var el = e.detail.elt; if (el && el.closest('#apply-form, #rollout')) "
            "window.__seen.push(e.detail.pathInfo.requestPath); }); return 1")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(f"/v2/monitoring/apply?list=Lab&scope={scope}&device=r6&device=r2"))
            b.wait_for("var c=document.querySelector('#apply-confirm');"
                       "return window.Alpine && c && !c.disabled && !document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')", 30)
            before = b.js(order)
            assert len(before) == 2, (before, b.js(
                "var n = document.querySelector('#apply-nothing') || "
                "document.querySelector('#apply-preview');"
                "return n.textContent.replace(/\\s+/g, ' ').slice(0, 900)"))
            # C883: before any confirm, neither note is drawn (`hidden` lost to `.notice`'s
            # display, and "The deploy is running…" was on every preview).
            assert b.js(_DRAWN, "apply-locked") is False and b.js(_DRAWN, "apply-ended") is False
            # Before the confirm: a move is busy on itself, every button waiting with it, and
            # the new order arrives.
            b.click(f'button[aria-label="Move {before[0]} later"]')
            busy = b.wait_for(
                "var x=document.querySelector('button.htmx-request[data-reorder]');"
                "var all=document.querySelectorAll('#apply-preview button');"
                "return x && getComputedStyle(x.querySelector('.op-busy')).display !== 'none' && "
                "Array.prototype.every.call(all, function (y) { return y.disabled; }) && "
                "x.textContent", 10)
            assert "Moving…" in busy, busy
            b.wait_for("var o=(function () {" + order + "})(); return o.length === 2 && "
                       f"o[0] === {json.dumps(before[1])}", 15)
            moved = b.js(order)
            assert moved == [before[1], before[0]], moved
            b.wait_for("var c=document.querySelector('#apply-confirm');"
                       "return window.Alpine && c && !c.disabled && !document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')", 30)
            # The confirm starts the batch, held running at its first device.
            b.click("#apply-confirm")
            assert running.wait(30), "the batch never reached its first device"
            b.wait_for("return !!document.querySelector('#apply-job')", 15)
            # While it runs: the order cannot change it, so every control says so and does
            # nothing; the note is shown; a click sends no request.
            locked = b.wait_for(
                "var n=document.querySelector('#apply-locked');"
                "if (!n || getComputedStyle(n).display === 'none') return null;"
                "var m=document.querySelectorAll('#apply-form button[data-reorder]');"
                "return Array.prototype.map.call(m, function (y) { return [y.disabled,"
                " y.getAttribute('title')]; })", 10)
            assert b.js(_DRAWN, "apply-ended") is False
            assert locked and all(d and t.startswith("The deploy is running in the order you "
                                                     "confirmed") for d, t in locked), locked
            b.js(seen)
            for label in (f"Move {moved[1]} earlier", f"Move {moved[0]} later"):
                b.js(f"document.querySelector('button[aria-label=\"{label}\"]').click(); "
                     "return 1")
            time.sleep(2)
            assert b.js("return window.__seen") == [], "a locked control asked for a re-plan"
            assert b.js(order) == moved, "the order the batch runs in is still drawn"
        finally:
            release.set()
            b.go("about:blank")
            browser.close_socketio_sessions()


def test_a_real_browser_finds_the_profile_apply_locked_while_its_batch_runs(
        lab, monkeypatch, r6_probe_unsent, r2_snmp_down):
    """C602 on the monitoring profile's Apply (the page of the operator's walk): once the batch
    is confirmed and running, its rollout controls are disabled saying why, the note is shown,
    and a click sends nothing."""
    import threading
    import time

    import routes.deploy as rd
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from modules.nsot import listref
    from tests.test_coverage_page import R2, R6
    monkeypatch.setattr(listref, "active", lambda: listref.resolve("Lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.device.load_saved_devices", lambda *a, **k: [dict(R2), dict(R6)])
    monkeypatch.setattr("modules.device_page._cached", lambda name, *_l: (r2_snmp_down, "", ""))
    running, release = threading.Event(), threading.Event()

    def spy(entry, list_name, rows, authorise, **kw):
        running.set()
        release.wait(30)
        return {"device": entry["artifact"].device, "outcome": "deployed", "commands": ["x"]}
    monkeypatch.setattr(rd, "_deploy_one", spy)
    monkeypatch.setattr(rd, "_commit_batch_golden", lambda *a, **k: {})
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/monitoring/apply?list=Lab&scope=profile&device=r6"))
            b.wait_for("var c=document.querySelector('#apply-confirm');"
                       "return window.Alpine && c && !c.disabled && !document.querySelector('.htmx-swapping, .htmx-settling, .htmx-request')", 30)
            # C883: drawn, not merely `hidden` (the attribute was set while the note showed).
            assert b.js(_DRAWN, "apply-locked") is False
            b.click("#apply-confirm")
            assert running.wait(30), "the batch never reached its device"
            locked = b.wait_for(
                "var n=document.querySelector('#apply-locked');"
                "if (!n || getComputedStyle(n).display === 'none') return null;"
                "var m=document.querySelectorAll('#rollout button[data-reorder]');"
                "return Array.prototype.map.call(m, function (y) { return [y.textContent.trim(),"
                " y.disabled, y.getAttribute('title')]; })", 10)
            # Earlier and Later ask nothing, so they have no busy words (C888).
            assert locked and [x[0] for x in locked] == ["Earlier", "Later",
                                                         "Leave outLeaving out…"], locked
            assert all(d and t.startswith("The batch is running in the order you confirmed")
                       for _w, d, t in locked), locked
            # A request FROM the locked controls; the running card's own redraws (each step,
            # since the one stepper) and the badge's are reads the batch announces.
            b.js("window.__seen = []; document.body.addEventListener('htmx:beforeRequest',"
                 "function (e) { var el = e.detail.elt; if (el && el.closest('#apply-form, "
                 "#rollout')) window.__seen.push(e.detail.pathInfo.requestPath); });"
                 "document.querySelector('button[aria-label=\"Leave r6 out of this batch\"]')"
                 ".click(); return 1")
            time.sleep(2)
            assert b.js("return window.__seen") == [], "a locked control asked for a re-plan"
        finally:
            release.set()
            b.go("about:blank")
            browser.close_socketio_sessions()
