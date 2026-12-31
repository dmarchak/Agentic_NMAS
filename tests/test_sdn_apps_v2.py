"""SDN › Apps on v2 (P6, C2677; the signed board docs/boards/controller-app-deploy.html,
artboards A to H, J and L): through the real app, the real routes and templates, the real plan,
post-check and receipt store, with `deploy_op.Sources` faked at its seam (the registry and the
controller host's reads are not wired yet) and the transport's send faked.

Cases, each planted:
- the tab is on every SDN page, under the strict policy; with the sources not wired, it says
  what is not built and draws nothing as known;
- the controller card leads with what it runs against Mercury's record (a drift line names
  both sides), its last deploy with its receipt, and the apps grouped by what to do;
- an app's page draws its versions with their state and pins, a Draft never offered, and the
  preview of the running version disabled with its reason on hover;
- the preview draws the plan (the set in load order, the change, the drop-in before and after,
  what the post-check waits for with its placeholder bound, the window, the rollback, the
  hash) and one confirm naming the work; a refused plan draws each refusal; a plan that
  changes nothing offers the redeploy (K4);
- the confirm starts the job and answers its running card, busy on itself; the job deploys and
  its card is then the result, green only when everything came back; the receipt downloads as
  JSON and is on History; a confirm whose plan moved sends nothing and names what moved;
- every route is declared in the gate table, the invalidation map and the operation stages."""

import json
import re
import time
from html import unescape

import pytest

from modules import csp
from modules import controller_deploy_receipts as deploy_receipts
from modules.apps import deploy_op
from modules.nsot import capture_job
from tests.test_controller_deploy_op import ALL_BACK_TWO, CTL, HEADER, UNIT, FakeSources
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

NET = "Default"


@pytest.fixture
def apps(networks, tmp_path, monkeypatch):  # noqa: F811 - the fixture, used
    src = FakeSources(tmp_path / "src")
    monkeypatch.setattr(deploy_op, "SOURCES", src)
    import app as A
    return {"client": A.app.test_client(), "src": src}


def fields(html):
    return {m.group(1): unescape(m.group(2)) for m in
            re.finditer(r'<input type="hidden" name="([a-z]+)" value="([^"]*)"', html)}


def through_preview(c, data):
    """POST the deploy's preview, which answers at once with its job's reading card (C2791);
    wait for the job the card names and return what the card's own redraw draws once it
    ended. A card naming no job (refused in the request) is returned as it is."""
    r = c.post("/v2/sdn/apps/preview", data=data)
    html = r.get_data(as_text=True)
    found = re.search(r'data-preview-job="([0-9a-f]{32})"', html)
    if not found:
        return r
    assert r.status_code == 202, html
    assert capture_job.wait(found.group(1), 30), "the preview's job did not end in 30 s"
    (again,) = re.findall(r'hx-get="([^"]*/apps/preview/job/[0-9a-f]{32}[^"]*)"', html)
    return c.get(unescape(again))


def preview(c, chosen="of_versions=1.0.0", **extra):
    return through_preview(c, dict({"list": NET, "controller": CTL, "set": chosen}, **extra))


def confirm(c, html):
    f = fields(html)
    r = c.post("/v2/sdn/apps/confirm", data={k: f[k] for k in
                                             ("list", "controller", "set", "hash", "parts")})
    assert r.status_code == 202, r.get_data(as_text=True)
    job = re.search(r'hx-get="/v2/sdn/apps/run/([0-9a-f]+)', r.get_data(as_text=True)).group(1)
    assert capture_job.wait(job, 60)
    return r, c.get(f"/v2/sdn/apps/run/{job}").get_data(as_text=True)


def as_recorded(src):
    """The controller's stored read as the record's deploy left it: its unit's command line
    loading the recorded apps and its drop-in the record's render."""
    from modules.apps import channel
    from tests.test_controller_deploy import MANAGER

    req = deploy_receipts.record(NET, CTL)["request"]
    paths = " ".join(f"/opt/ryu-apps/{a['name']}/{a['version']}/{a['name']}.py"
                     for a in req["apps"])
    show = (f"User=ryu\nExecStart={{ path={MANAGER} ; argv[]={MANAGER} --observe-links {paths} "
            "; ignore_errors=no ; start_time=[n/a] ; pid=0 ; code=(null) ; status=0/0 }\n")
    cat = f"{HEADER}\n{channel.render_dropin(req, MANAGER)}"
    src.controller_read = lambda n, c: {"state": "ok", "at": "2026-11-08T05:00:00Z",
                                        "show": show, "cat": cat, "health": {},
                                        "observed": None, "error": ""}


def deploy(a, chosen="of_versions=1.0.0"):
    html = preview(a["client"], chosen).get_data(as_text=True)
    a["src"].reads = [ALL_BACK_TWO]
    return confirm(a["client"], html)


# ── the tab ───────────────────────────────────────────────────────────────────────────────────

def test_the_apps_tab_is_on_every_sdn_page_under_the_strict_policy(apps):
    c = apps["client"]
    for path in ("/v2/sdn", "/v2/sdn/flows", "/v2/sdn/apps"):
        r = c.get(path)
        assert r.status_code == 200 and r.headers["Content-Security-Policy"] == \
            csp.STRICT_POLICY
        assert 'href="/v2/sdn/apps?list=Default"' in r.get_data(as_text=True)
    html = c.get("/v2/sdn/apps").get_data(as_text=True)
    assert "<h1>SDN · Apps" in html and 'aria-current="page">Apps</a>' in html
    assert "nmas:controller_deploy from:body" in html
    # The effect: drawing the tab on every page sent nothing and wrote no receipt.
    assert apps["src"].sent == [] and deploy_receipts.read(NET)["rows"] == []


def test_sources_not_wired_say_what_is_not_built_and_draw_nothing_as_known(apps, monkeypatch):
    monkeypatch.setattr(deploy_op, "SOURCES", deploy_op.Unwired())
    html = apps["client"].get("/v2/sdn/apps").get_data(as_text=True)
    assert "controller hosts can't be listed:" in unescape(html)
    assert unescape(deploy_op.NOT_WIRED["controllers"]) in unescape(html)
    assert "apps-ctl" not in html
    # The effect: a page read writes no receipt (CLAUDE.md, "A read writes nothing").
    assert deploy_receipts.read(NET)["rows"] == []


@pytest.mark.parametrize("state, red", [("no_export", False), ("unreadable", True)])
def test_no_export_is_said_once_by_its_card_and_an_unreadable_one_in_red(apps, monkeypatch,
                                                                       state, red):
    """Stage 5 step 6: with nothing committed the export card says the controller hosts can't
    be listed without one and offers the export; a red "can't be listed" notice under it said
    it again. Now drawn only when the export cannot be read, never for one not committed."""
    error = {"no_export": f"they are read from {NET}'s committed NSOT export, and {NET} has "
                          "no committed NSOT export: export it first",
             "unreadable": f"they are read from {NET}'s committed NSOT export, and its hash is "
                           "not its own"}[state]
    monkeypatch.setattr(apps["src"], "controllers",
                        lambda network: {"state": state, "error": error, "controllers": []})
    html = unescape(apps["client"].get("/v2/sdn/apps").get_data(as_text=True))
    assert ("controller hosts can't be listed:" in html) is red
    assert ("notice-danger apps-none" in html) is red
    assert "has no SDN controller host to deploy apps to" not in html
    # The effect: drawing the tab sent nothing to any controller.
    assert apps["src"].sent == []


def test_the_controller_card_leads_with_the_record_and_groups_the_apps(apps):
    c = apps["client"]
    html = c.get("/v2/sdn/apps").get_data(as_text=True)
    assert "no deploy through Mercury" in html and "none through Mercury" in html
    assert "Registered, not in the set (1)" in html
    # No record: the whole-set preview is disabled, its reason on hover.
    assert re.search(r'disabled aria-disabled="true" title="Mercury&#39;s record holds no set '
                     r'for ctl: choose an app&#39;s version on its page"', html)
    _, done = deploy(apps)
    assert "Deployed" in done
    as_recorded(apps["src"])
    html = c.get("/v2/sdn/apps").get_data(as_text=True)
    assert "runs Mercury&#39;s record" in html
    assert "A newer Published version (1)" in html and "1.1.0 Published" in html
    rid = deploy_receipts.read(NET)["rows"][0]["id"]
    assert f'/v2/sdn/apps?list={NET}&amp;receipt={rid}' in html
    assert "kind=controller_deploy" in html


def test_drift_names_both_sides_and_offers_the_redeploy(apps):
    deploy(apps)
    apps["src"].cat = f"{HEADER}\n[Service]\nUser=ryu\n"
    html = apps["client"].get("/v2/sdn/apps").get_data(as_text=True)
    assert "differs from Mercury&#39;s record" in html
    assert "<td>The drop-in</td>" in html and "<strong>not that render</strong>" in html
    assert "Preview the redeploy…" in html


def test_an_app_s_page_draws_its_versions_and_never_offers_the_running_one(apps):
    deploy(apps)
    html = apps["client"].get(f"/v2/sdn/apps?app=of_versions&controller={CTL}") \
        .get_data(as_text=True)
    assert "› of_versions" in html and "Versions (2)" in html
    assert html.count("Published</span>") == 2 and "running</span>" in html
    assert 'title="1.0.0 is what ctl runs: choose another version"' in html
    picked = apps["client"].get(f"/v2/sdn/view?tab=apps&app=of_versions&controller={CTL}"
                                "&v=1.1.0").get_data(as_text=True)
    assert "Preview deploying 1.1.0…" in picked
    assert fields(picked)["set"] == "of_versions=1.1.0"
    assert "What 1.1.0 declares" in picked and "/of_versions/health" in picked


# ── the preview ───────────────────────────────────────────────────────────────────────────────

def test_the_preview_draws_the_plan_and_one_confirm_naming_the_work(apps):
    r = preview(apps["client"])
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
    assert "Deploy to ctl: of_versions None → 1.0.0" not in html
    assert "The set, in load order" in html and "<strong>1.0.0</strong> added" in html
    assert "The drop-in, before and after" in html and 'class="apps-add"' in html
    # The premise corrected (2026-11-11): the bounds are measured, and drawn as the two they
    # are, each naming where it is counted from; no bound is a placeholder now.
    assert "placeholder" not in html and "Planned-restart window" in html
    assert "<strong>75 s</strong> of the apply's outcome being read back" in unescape(html)
    assert "<strong>55 s</strong> after Ryu first answers" in html
    f = fields(html)
    assert len(f["hash"]) == 64 and json.loads(f["parts"])["the request"]
    assert ("Deploy of_versions 1.0.0 and restart ctl, with no rollback" in html)
    assert html.count('hx-post="/v2/sdn/apps/confirm') == 1
    assert 'data-holds-live="review"' in html


def test_each_switch_that_can_connect_is_drawn_with_both_sides_of_its_check(apps):
    """C2710: the conformance table draws board controller-app-deploy C's columns, each
    switch's profile entry, the versions it speaks, the hello limit and the common versions
    with the controller's hello against that limit."""
    html = unescape(preview(apps["client"]).get_data(as_text=True))
    assert ("<th scope=\"col\">Switch</th><th scope=\"col\">Profile entry</th>"
            "<th scope=\"col\">Switch speaks</th>") in html
    for sw in ("sw-a", "sw-b"):
        assert (f"<tr><td>{sw}</td><td>arista_eos 4.17 to below 4.18</td><td>1.0, 1.3</td>"
                "<td>1.3</td><td>1.0, 1.3; hello 1.3 is not above 1.3</td>") in html, sw
    # The effect: the preview that drew the checks staged and sent nothing.
    assert apps["src"].sent == [] and apps["src"].held_at_send == []


def test_a_refused_plan_draws_each_refusal_naming_what_it_compared(apps):
    apps["src"].user = "root"
    apps["src"].host_reads = lambda n, c: {"state": "ok", "show": "User=root\n", "ls": "",
                                           "cat": "", "at": 1.0, "error": ""}
    r = preview(apps["client"])
    html = unescape(r.get_data(as_text=True))
    assert r.status_code == 409 and "refused before anything was staged" in html
    assert "can't tell ryu-manager.service's User or command line" in html
    assert "/opt/ryu-apps cannot be staged into: it is unreadable" in html
    assert 'hx-post="/v2/sdn/apps/confirm' not in html
    # The effect: a refused plan stages and sends nothing.
    assert apps["src"].sent == [] and apps["src"].held_at_send == []


def test_c2791_the_preview_answers_at_once_and_in_progress_keeps_it(apps):
    """C2791: the preview's reads (the controller host, the controller, each app's /health)
    run as a job, so a slow host never holds the request past the edge proxy's 100 s: the
    request answers with a reading card at once, In progress lists the job with the page that
    reopens it, and the card redraws as the plan when the job announces."""
    import threading

    from modules import in_flight

    gate, slow = threading.Event(), apps["src"].host_reads
    apps["src"].host_reads = lambda n, c: (gate.wait(20), slow(n, c))[1]
    c = apps["client"]
    try:
        r = c.post("/v2/sdn/apps/preview", data={"list": NET, "controller": CTL,
                                                 "set": "of_versions=1.0.0"})
        html = r.get_data(as_text=True)
        assert r.status_code == 202, html
        assert "Reading ctl…" in html and "Nothing is sent" in html
        assert 'hx-trigger="nmas:controller_preview from:body"' in html
        job = re.search(r'data-preview-job="([0-9a-f]{32})"', html).group(1)
        assert capture_job.get(job)["state"] == "running"
        (row,) = [j for j in capture_job.card_jobs() if j["job"] == job]
        assert row["page"] == f"/v2/sdn/apps?list={NET}&preview_job={job}"
        # Reopened from In progress while it reads: the tab loads the job's card.
        page = c.get(row["page"]).get_data(as_text=True)
        assert f'hx-get="/v2/sdn/apps/preview/job/{job}?list={NET}"' in page
        assert "Reading ctl…" in c.get(f"/v2/sdn/apps/preview/job/{job}?list={NET}")\
            .get_data(as_text=True)
    finally:
        gate.set()
    assert capture_job.wait(job, 30)
    done = c.get(f"/v2/sdn/apps/preview/job/{job}?list={NET}")
    assert done.status_code == 200 and "The set, in load order" in done.get_data(as_text=True)
    assert len(fields(done.get_data(as_text=True))["hash"]) == 64
    ended = in_flight.page_finished_row(row, "someone-else@example.invalid")
    assert (ended["level"], ended["words"]) == ("ok", "previewed: waits for your Deploy")
    # The effect: the preview sent nothing.
    assert apps["src"].sent == [] and apps["src"].held_at_send == []


def test_c2791_a_preview_job_that_stopped_or_is_gone_says_so(apps):
    def broken(n, c):
        raise OSError("the controller host closed the connection")
    apps["src"].host_reads = broken
    r = preview(apps["client"])
    html = unescape(r.get_data(as_text=True))
    assert r.status_code == 409 and "No plan for ctl" in html
    assert ("the preview stopped with an error: OSError: the controller host closed the "
            "connection. Nothing was sent") in html
    gone = apps["client"].get(f"/v2/sdn/apps/preview/job/{'0' * 32}?list={NET}")
    assert gone.status_code == 409
    assert "this server has no record of that preview" in gone.get_data(as_text=True)
    assert apps["src"].sent == [] and apps["src"].held_at_send == []


def test_a_malformed_set_is_refused_before_anything_is_read(apps):
    r = preview(apps["client"], chosen="of_versions")
    assert r.status_code == 400 and "is not name=version" in unescape(r.get_data(as_text=True))
    # The effect: nothing was sent to the controller and no receipt was written.
    assert apps["src"].sent == [] and deploy_receipts.read(NET)["rows"] == []


def test_a_plan_that_changes_nothing_offers_the_redeploy(apps):
    _, done = deploy(apps)
    rec = deploy_receipts.record(NET, CTL)
    from modules.apps import channel
    apps["src"].cat = (f"# /lib/systemd/system/{UNIT}\n[Service]\n\n{HEADER}\n"
                       + channel.render_dropin(rec["request"], "/opt/ryu-venv/bin/ryu-manager"))
    html = preview(apps["client"]).get_data(as_text=True)
    assert "Deploy to ctl: no app changes" in html and "Nothing to deploy" in html
    assert "Redeploy the same set and restart ctl…" in html
    assert 'hx-post="/v2/sdn/apps/confirm' not in html
    full = preview(apps["client"], redeploy="1").get_data(as_text=True)
    assert ("Redeploy the same set and restart ctl, expecting sw-b (2) to reconnect</span>"
            in full), full


# ── the confirm ───────────────────────────────────────────────────────────────────────────────

def test_the_confirm_runs_busy_on_itself_and_ends_in_its_result_and_receipt(apps):
    r, done = deploy(apps)
    running = r.get_data(as_text=True)
    assert 'aria-busy="true"' in running and "Deploying…" in running
    assert 'hx-trigger="nmas:controller_deploy from:body"' in running
    assert "Deployed: ctl runs" in done and "badge-ok" in done
    [row] = deploy_receipts.read(NET)["rows"]
    assert row["outcome"] == "deployed"
    got = apps["client"].get(f"/v2/sdn/apps/receipt/{row['id']}.json")
    assert got.status_code == 200 and json.loads(got.get_data())["id"] == row["id"]
    card = apps["client"].get(f"/v2/sdn/apps?receipt={row['id']}").get_data(as_text=True)
    assert f"Receipt: {CTL}," in card and "Download the receipt (JSON)" in card
    from modules import history_sources as HS
    from modules.nsot import listref
    got = HS.timeline(listref.resolve(NET), kinds=["controller_deploy"])
    assert [e["outcome"] for e in got["events"]] == ["deployed"], got["errors"]
    assert got["events"][0]["kind"] == "controller_deploy"


def test_the_running_deploy_is_drawn_as_its_stages(apps, monkeypatch):
    """C3163: five stages, the post-check's counts under Checking while it reads; once the
    receipt is being written, a rollback that never ran reads not needed, never pending."""
    from modules.apps import deploy_op
    from modules.nsot import capture_job
    job = "0" * 32
    now = time.time()
    steps = {k: {"state": "done", "since": now - 60 + i, "at": now - 59 + i}
             for i, k in enumerate(("plan", "window", "stage", "command"))}
    steps["post-check"] = {"state": "running", "since": now - 50, "at": now, "reads": 4,
                           "missing_switches": 2}
    monkeypatch.setattr(capture_job, "get", lambda _j: {"state": "running", "list": NET})
    monkeypatch.setattr(deploy_op, "progress", lambda _j: {
        "steps": steps, "controller": CTL, "actor": "a@b", "plan_sha256": "f" * 64})

    def drawn():
        html = apps["client"].get(f"/v2/sdn/apps/run/{job}").get_data(as_text=True)
        return html, re.findall(r'class="run-stage run-stage-(\w+)" data-stage="(\w+)"', html)

    html, got = drawn()
    assert got == [("done", "planned"), ("done", "staging"), ("done", "applying"),
                   ("running", "checking"), ("waiting", "done")]
    assert "4 reads: 2 switches" in html and "data-run-since" in html
    steps["post-check"].update(state="done")
    steps["record"] = {"state": "running", "since": now, "at": now}
    html, got = drawn()
    assert got[3:] == [("done", "checking"), ("running", "done")]
    assert re.search(r'run-step-skipped" data-step="rollback"', html)
    from modules import sdn_apps_page
    assert {s["key"]: s["state"] for s in sdn_apps_page.run_card(job)["steps"]}[
        "rollback"] == "skipped"


def test_a_confirm_whose_plan_moved_sends_nothing_and_names_what_moved(apps):
    html = preview(apps["client"]).get_data(as_text=True)
    apps["src"].cat = f"{HEADER}\n[Service]\nUser=ryu\n"
    _, done = confirm(apps["client"], html)
    assert apps["src"].sent == []
    text = unescape(done)
    assert "Refused" in done and "What moved: the drop-in before (" in text


def test_an_unknown_outcome_offers_the_rollback_as_a_preview_never_runs_it(apps):
    deploy(apps)
    html = preview(apps["client"], "of_versions=1.1.0").get_data(as_text=True)
    apps["src"].send = lambda dev, tplan: {"ok": False, "step": "done", "command_sent": True,
                                           "error": "outcome.json did not read",
                                           "printed": None, "outcome": None, "staged": [],
                                           "not_staged": []}
    _, done = confirm(apps["client"], html)
    assert "outcome is not known" in unescape(done) and "badge-muted" in done
    assert "Preview a rollback…" in done and "Open its Needs attention row" in done
    form = re.search(r'<form class="apps-act".*?</form>', done, re.S).group(0)
    assert fields(form)["set"] == "of_versions=1.0.0"
    assert deploy_receipts.read(NET)["rows"][0]["outcome"] == "unknown"


class TestInProgressListsADeploy:
    """C3601's last caller: an app's deploy started and left is listed by In progress with
    SDN › Apps as its link, which loads the job's card; its row is green only for deployed
    (the run answers ``ok`` whatever its receipt's outcome)."""

    def _done(self, apps, monkeypatch, html):
        from modules import in_flight
        monkeypatch.setattr("modules.nsot.device_ops.in_flight", lambda name, now: [])
        monkeypatch.setattr("modules.seen_runs.is_seen", lambda viewer, job: False)
        confirm(apps["client"], html)
        (done,) = [f for f in in_flight.chip([], "test-person@example.invalid")["finished"]
                   if (f.get("href") or "").startswith(f"/v2/sdn/apps?list={NET}&deploy_job=")]
        return done

    def test_a_deploy_is_listed_green_and_its_page_loads_its_card(self, apps, monkeypatch):
        html = preview(apps["client"]).get_data(as_text=True)
        apps["src"].reads = [ALL_BACK_TWO]
        done = self._done(apps, monkeypatch, html)
        assert (done["level"], done["words"]) == ("ok", f"{CTL}: Deployed"), done
        page = apps["client"].get(done["href"]).get_data(as_text=True)
        m = re.search(r'id="apps-deploy-job" hx-get="(/v2/sdn/apps/run/[0-9a-f]+[^"]*)" '
                      r'hx-trigger="load"', page)
        assert m, page[page.find("apps-deploy-job") - 200:][:600]
        card = apps["client"].get(m.group(1).replace("&amp;", "&")).get_data(as_text=True)
        assert "Deployed: ctl runs" in card

    def test_a_refused_deploy_is_red_with_its_reason(self, apps, monkeypatch):
        html = preview(apps["client"]).get_data(as_text=True)
        apps["src"].cat = f"{HEADER}\n[Service]\nUser=ryu\n"
        done = self._done(apps, monkeypatch, html)
        assert done["level"] == "danger", done
        assert done["words"].startswith(f"{CTL}: Refused: "), done


def test_the_apps_tab_reads_only_a_job_id_shaped_deploy_job(apps):
    """The review of C3601's slice (C4260): a crafted ``deploy_job`` such as
    ``../../devices/x`` would have made the tab load another page's HTML into itself; the tab's
    view keeps only a job id's shape (`capture_job.job_id`), the one check every page link
    reads."""
    from modules import sdn_apps_page

    for bad in ("../../../devices/x", "0" * 31 + "/", "A" * 32, "0" * 33, "", None):
        assert sdn_apps_page.apps_view(NET, {"deploy_job": bad})["deploy_job"] == "", bad
    good = "0123456789abcdef" * 2
    assert sdn_apps_page.apps_view(NET, {"deploy_job": f" {good} "})["deploy_job"] == good


def test_the_routes_are_declared_everywhere_a_mutating_route_must_be():
    from modules import invalidation, operation_stages, route_gates
    assert route_gates.GATES["sdn_v2.apps_confirm"].kind == "confirm"
    assert route_gates.GATES["sdn_v2.apps_preview"].kind == "reveal"
    assert "controller_deploy" in invalidation.DECLARED["sdn_v2.apps_confirm"]
    assert operation_stages.STAGES["sdn_v2.apps_confirm"].preview == "sdn_v2.apps_preview"
    assert operation_stages.HISTORY["sdn_v2.apps_confirm"] == ("controller_deploys",)
