"""The one-decision out-of-band onboarding on v2 (routes/oob_onboard_v2.py, templates/v2/
_oob_source.html, _oob_onboard.html, oob_run.html, Devices' _in_progress_panel.html; boards A to
D of docs/boards/oob-onboarding.html), with C1591 (Console servers' whole fingerprint) and C1595
(the running cards say leaving is safe).

Through the Flask client on tests/test_oob_onboard.OobWorld (the fake NetBox, the fake console,
the relay in intent; Create, its undo, the MAC's record and SSH stood in for):

- Add device › Address from draws Out-of-band (console) beside the three, disabled until the
  name is given and eligible, its reason and the link that fixes it said;
- Review the plan with it draws ONE review card in Add device (no Create button): the derived
  fields, the console path with the server's whole fingerprint, the program, ONE button;
- the confirm refuses with nothing sent (no reason, a moved hash naming both, not a verified
  person), and otherwise answers at once with THE stepper and "Safe to leave this page: the run
  continues"; the card then draws the record's result; the run has its own page;
- In progress: a console run's row opens its stepper, in the top bar's list and on Devices.
"""

import re
import types

import pytest

from modules.nsot import console_ztp as Z
from modules.nsot import oob_onboard as O
from tests.test_console_ztp import LIST
from tests.test_devices_v2 import _reads_counted
from tests.test_onboard_v2 import _planned
from tests.test_oob_onboard import FAST, FIELDS, OobWorld, _held, answers

PERSON = "operator@example.invalid"
QUICK = O.Timings(settle_s=0.05, quiet_s=0.3, step_timeout_s=3.0, poll_s=0.02, bound_s=60.0,
                  copy_timeout_s=5.0, key_settle_s=0.0, answer_bound_s=1.0,
                  answer_every_s=0.01)
FINGERPRINT = "SHA256:YdT9QQPLZ6e6h7X/HyPEFfOjoBxgAIS5jVa+lpFbujE"


@pytest.fixture
def world(tmp_path, monkeypatch):
    w = OobWorld(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.netbox_client._nb_ready",
                        lambda: (True, "", w.fake, "http://nb.invalid"))
    monkeypatch.setattr("modules.nsot.ztp_relayed.intent_everywhere", lambda: w.facts)
    monkeypatch.setattr(O, "_plan", w.plan_builder)
    monkeypatch.setattr(O, "_create", w.create)
    monkeypatch.setattr(O, "undo_created", w.undo)
    monkeypatch.setattr(O, "_record_mac", w.record_mac)
    monkeypatch.setattr(O, "DEFAULT_TIMINGS", QUICK)
    monkeypatch.setattr("modules.readers.reachability.probe", w.probe)
    monkeypatch.setattr("modules.integration_groups.network_names", lambda: [LIST])
    yield w
    w.server.close()


@pytest.fixture
def client():
    import app as nmas
    return nmas.app.test_client()


@pytest.fixture
def person(monkeypatch):
    from modules import identity
    who = types.SimpleNamespace(actor=PERSON, kind="person", peer="192.0.2.5",
                                is_identified=True)
    monkeypatch.setattr(identity, "require", lambda *a, **k: (who, None))
    monkeypatch.setattr(identity, "actor_verification",
                        lambda actor: "access" if actor == PERSON else "none")
    return who


def _text(r) -> str:
    return r.get_data(as_text=True)


def _untouched(world):
    """What the world records of a run reaching anything: the console's accepted connections,
    the devices created and undone, the MACs recorded and the addresses probed. Drawing a
    page or a source line adds to none of them."""
    return (world.server.accepted, list(world.created), list(world.undone), list(world.macs),
            list(world.probes))


def _hidden(html: str) -> dict:
    form = html.rsplit('hx-post="/v2/onboard/oob/confirm"', 1)[1].split("</form>")[0]
    return dict(re.findall(r'<input type="hidden" name="([a-z_]+)" value="([^"]*)"', form))


def _wait(job: str):
    from modules.nsot import capture_job
    assert capture_job.wait(job, 30), "the job did not end within 30 s"
    return capture_job.get(job)


ADD = dict(FIELDS, address_source="ztp_console", mgmt_ip="", mgmt_mask="", mgmt_mac="",
           manager_interface="", manager_gateway="", ztp_router="")


# ── Add device's option (board A) ─────────────────────────────────────────────────────────

@pytest.mark.usefixtures("reader_stores_in_tmp")
class TestTheOption:
    def test_the_form_draws_four_sources_the_fourth_waiting_for_a_name(self, client,
                                                                       monkeypatch):
        from modules import csp
        planned = _planned(monkeypatch)
        r = client.get("/v2/onboard/new?list=Default")
        assert planned == [], "drawing the form built a plan or ran an onboarding"
        html = _text(r)
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        field = html.split('<select id="f-ob-source"')[1].split("</div>")[0]
        assert 'hx-get="/v2/onboard/oob/source?list=Default"' in field
        assert 'hx-swap-oob' not in field, "the page draws the line in place"
        assert 'hx-trigger="change from:#f-ob-hostname"' in field, "no load without a name"
        assert re.search(r'<option value="ztp_console" disabled>Out-of-band \(console\)', field)
        assert "Out-of-band (console) is checked once the name is given" in field
        assert html.count('<option value="ztp_console"') == 1

    def test_an_eligible_device_enables_it(self, world, client):
        _held()
        html = _text(client.get(f"/v2/onboard/oob/source?list_name={LIST}&hostname=edge1"
                                "&address_source=ztp_console"))
        assert '<option value="ztp_console" selected>' in html
        assert "Out-of-band (console) is available: NetBox shows edge1's console path" in html
        assert '<span class="set-origin ob-oob-why" id="ob-oob-why" hx-swap-oob="true"' in html
        assert re.search(r"data-oob-state=\"ok\" title=\"As NetBox's Planned devices were "
                         r"read, \d{4}-", html), "when it was read, on hover (C3166)"
        assert "<select" not in html, "the options alone: the select keeps its own attributes"
        assert world.server.accepted == 0, "choosing a source reached the console server"

    def test_a_port_with_no_record_is_disabled_with_its_reason_and_fix(self, world, client):
        from modules.nsot import console_servers
        console_servers.remove_port(world.sport["id"], actor=PERSON)
        _held()
        before = _untouched(world)
        html = _text(client.get(f"/v2/onboard/oob/source?list_name={LIST}&hostname=edge1"))
        assert _untouched(world) == before, "drawing the source line reached something"
        assert '<option value="ztp_console" disabled>' in html
        assert "has no record in Mercury, so Mercury does not know how to reach it." in html
        assert '<a href="/v2/settings/installation?tab=console">Open Console servers</a>' in html

    def test_no_console_path_links_the_device_s_netbox_page(self, world, client):
        world.fake.store["dcim/cables"] = [c for c in world.fake.store["dcim/cables"]
                                           if c["id"] != world.cable["id"]]
        _held()
        before = _untouched(world)
        html = _text(client.get(f"/v2/onboard/oob/source?list_name={LIST}&hostname=edge1"))
        assert _untouched(world) == before, "drawing the source line reached something"
        assert "No console path in NetBox for edge1" in html
        assert (f'<a href="http://nb.invalid/dcim/devices/{world.dev["id"]}/" target="_blank" '
                'rel="noopener">Open edge1 in NetBox</a>') in html


# ── the one review (board B) ──────────────────────────────────────────────────────────────

class TestTheReview:
    def test_review_the_plan_draws_one_card_and_one_button(self, world, client, monkeypatch):
        monkeypatch.setattr("modules.host_keys.held", lambda ip: None)
        r = client.post("/v2/onboard/preview", data=ADD)
        html = _text(r)
        assert r.status_code == 200, html
        assert 'id="onboard-add"' in html and 'id="oob-card"' in html
        assert 'id="ob-create"' not in html, "no Create button: the run creates"
        assert html.count("Onboard edge1 through its console</span>") == 1
        # A review reaches no console: the run, once confirmed, does.
        assert world.server.accepted == 0
        prog = html.split("data-oob-program>")[1].split("</pre>")[0]
        for line in ("hostname edge1", " ip address 192.0.2.14 255.255.255.252",
                     "ip default-gateway 192.0.2.13", "read back: show interfaces Vlan1",
                     "copy (priv_exec): copy tftp://192.0.2.10/edge1.cfg running-config⏎"):
            assert line in prog, line
        assert "ip route" not in prog
        for words in ("NetBox IPAM, the one address assigned to it", "relay1 GigabitEthernet3",
                      "Planned in NetBox (id", "no Kea subnet, reservation or MAC rule",
                      "this driver speaks no SSH"):
            assert words in html, words
        # C1639: the Address part and what the run creates name the default route the pending
        # intent carries beside the default gateway (the console program types the gateway only;
        # the route reaches the device in the copied bootstrap).
        assert ("192.0.2.13</span>, and a default route to it: "
                '<span class="mono">ip route 0.0.0.0 0.0.0.0 192.0.2.13</span>') in html
        assert ("default gateway 192.0.2.13 and a default route to it "
                "(ip route 0.0.0.0 0.0.0.0 192.0.2.13)") in html
        assert len(_hidden(html)["hash"]) == 64 and 'name="reason"' in html

    def test_the_console_server_s_whole_fingerprint_is_drawn(self, world, client,
                                                            monkeypatch):
        world.set_port(driver="raw_tcp", host=world.server.host, tcp_port=world.server.port,
                       jump_host="192.0.2.40", ssh_port=22, credential_ref="jump-key")
        monkeypatch.setattr("modules.host_keys.held", lambda ip: {
            "type": "ssh-ed25519", "fingerprint": FINGERPRINT, "kept_at": "2026-10-23T02:46Z"})
        html = _text(client.post("/v2/onboard/preview", data=ADD))
        assert f'ssh-ed25519 <span class="fp" data-fingerprint>{FINGERPRINT}</span>' in html
        # The fingerprint drawn is the one kept: the review asked the console server nothing.
        assert world.server.accepted == 0

    def test_a_refused_review_draws_its_checks_and_no_button(self, world, client, person):
        r = client.post("/v2/onboard/preview", data=dict(ADD, role="router"))
        html = _text(r)
        assert r.status_code == 409
        assert "The role:</strong> the out-of-band static path is built for a switch" in html
        assert "through its console</span>" not in html
        # Pressed anyway: the switch's own review, sent with the router's role, is refused at
        # the confirm and no console is asked.
        form = _hidden(_text(client.post("/v2/onboard/preview", data=ADD)))
        r = client.post("/v2/onboard/oob/confirm", data=dict(form, role="router",
                                                              reason="new switch"))
        assert r.status_code == 409, r.status_code
        assert world.server.accepted == 0

    def test_an_uplink_netbox_does_not_cable_is_asked_in_the_card(self, world, client):
        world.uncable()
        html = _text(client.post("/v2/onboard/preview", data=ADD))
        assert 'hx-post="/v2/onboard/oob/preview"' in html and 'name="uplink"' in html
        html = _text(client.post("/v2/onboard/oob/preview",
                                 data=dict(FIELDS, uplink="GigabitEthernet0/2", add="1")))
        assert "asked: typed in the review" in html
        assert "Onboard edge1 through its console</span>" in html


# ── the confirm and the run (boards B and C) ──────────────────────────────────────────────

class TestTheConfirm:
    def review(self, client):
        return _hidden(_text(client.post("/v2/onboard/preview", data=ADD)))

    def test_no_reason_is_refused_and_nothing_is_sent(self, world, client, person):
        form = self.review(client)
        r = client.post("/v2/onboard/oob/confirm", data=dict(form, reason=""))
        assert r.status_code == 409 and "a reason is given" in _text(r)
        assert world.server.accepted == 0

    def test_a_moved_hash_is_refused_naming_both(self, world, client, person):
        form = self.review(client)
        r = client.post("/v2/onboard/oob/confirm", data=dict(form, hash="0" * 64,
                                                              reason="new switch"))
        assert r.status_code == 409
        assert f"({'0' * 64} -&gt; {form['hash']})" in _text(r)
        assert world.server.accepted == 0

    def test_only_a_verified_person_confirms(self, world, client, monkeypatch, person):
        monkeypatch.setattr("modules.identity.actor_verification", lambda a: "none")
        form = self.review(client)
        r = client.post("/v2/onboard/oob/confirm", data=dict(form, reason="new switch"))
        assert r.status_code == 403 and "is confirmed by a verified person" in _text(r)
        assert world.server.accepted == 0

    def test_the_confirm_draws_the_stepper_at_once_then_the_result(self, world, client,
                                                                  person):
        world.consoles.append((b"", answers()))
        form = self.review(client)
        r = client.post("/v2/onboard/oob/confirm", data=dict(form, reason="new switch"))
        html = _text(r)
        assert r.status_code == 200, html
        assert 'hx-trigger="nmas:console_ztp from:body, nmas:device_progress from:body"' in html
        steps = re.findall(r'class="run-step run-step-([a-z_]+)" data-step="([a-z]+)"', html)
        assert steps[:3] == [("done", "preview"), ("done", "confirm"), ("running", "hold")]
        assert [k for _s, k in steps] == ["preview", "confirm"] + [
            k for k, *_ in O.run_stepper_steps()]
        assert "Safe to leave this page: the run continues." in html
        assert "Open this run's page – the run continues" in html
        job = re.search(r"job=([0-9a-f]{32})", html).group(1)
        run = re.search(r"run=([0-9T]+Z-[0-9a-f]{32})", html).group(1)
        assert _wait(job)["state"] == "done"
        card = _text(client.get(f"/v2/onboard/oob/card?list_name={LIST}&run={run}&job={job}"
                                "&hostname=edge1"))
        assert "onboarded, reachable: ready to Verify" in card
        assert "0c:00:08:75:80:01" in card and "Open edge1's page to Verify" in card
        page = _text(client.get(f"/v2/onboard/oob/run?list={LIST}&device=edge1"))
        assert 'id="oob-card"' in page and "onboarded, reachable: ready to Verify" in page

    def test_its_end_is_listed_until_its_run_page_is_opened(self, world, client, person):
        """C3082: the run's job names its run's own page, so In progress lists its end under
        "Finished, not opened yet", in its card's words and level, until that page is opened;
        the link reopens this run, never only the device's newest."""
        world.consoles.append((b"", answers()))
        form = self.review(client)
        html = _text(client.post("/v2/onboard/oob/confirm",
                                 data=dict(form, reason="new switch")))
        job = re.search(r"job=([0-9a-f]{32})", html).group(1)
        run = re.search(r"run=([0-9T]+Z-[0-9a-f]{32})", html).group(1)
        got = _wait(job)
        assert got["payload"] == {"run": run, "state": "ended", "level": "ok",
                                  "words": "onboarded, reachable: ready to Verify"}
        href = f"/v2/onboard/oob/run?list={LIST}&device=edge1&run={run}&job={job}"
        from modules import in_flight

        def finished():                               # what the top bar's list draws
            return [f for f in in_flight.chip([LIST], "")["finished"] if f.get("job") == job]
        (row,) = finished()
        assert (row["level"], row["words"], row["href"]) == (
            "ok", "onboarded, reachable: ready to Verify", href), row

        def chip():                                   # the top bar's list, as its viewer sees it
            return _text(client.get("/operations/in_flight", headers={"HX-Request": "true"}))
        listed = chip()
        assert f'<input type="hidden" name="job" value="{job}">' in listed
        assert '<span class="badge badge-ok">onboarded, reachable: ready to Verify</span>' \
            in listed
        # A newer run of the device, so the device's newest is not the one the link names.
        newer = dict(Z.get_run(LIST, run), id="29991231T235959000000Z-" + "f" * 32,
                     outcome="not_blank")
        Z.record(LIST, newer)
        newest = _text(client.get(f"/v2/onboard/oob/run?list={LIST}&device=edge1"))
        assert "not blank: nothing typed" in newest
        page = _text(client.get(f"/v2/onboard/oob/run?list={LIST}&device=edge1&run={run}"
                                f"&job={job}"))
        assert "onboarded, reachable: ready to Verify" in page
        assert "not blank: nothing typed" not in page
        assert f'name="job" value="{job}"' not in chip(), "opened, it is no longer listed"


class TestTheRunPage:
    def test_a_device_with_no_run_says_so(self, world, client):
        before = _untouched(world)
        html = _text(client.get(f"/v2/onboard/oob/run?list={LIST}&device=nosuch"))
        assert _untouched(world) == before, "drawing the run page reached something"
        assert "Nothing to show: nosuch has no console run in" in html

    def test_no_device_named_reads_as_a_sentence_never_no_this_in_no_that(self, world, client,
                                                                          monkeypatch):
        """Stage 5 step 6: with no device named the page's title was "No device named" in code
        type and its words "no device has no console run in no network"; the title names the
        page and the words say no device was named, the run store never asked."""
        asked = []
        monkeypatch.setattr(O, "latest_run", lambda *a: asked.append(a))
        html = _text(client.get(f"/v2/onboard/oob/run?list={LIST}"))
        title = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        assert title and title.group(1).strip().startswith("Console run"), title
        assert 'class="mono"' not in title.group(0)
        assert "No device was named, so there is no console run to show." in html
        assert "no device has no console run" not in html and "in no network" not in html
        assert asked == [], "with no device named, no run is looked up"

    def test_a_running_run_of_another_process_draws_its_stepper_from_the_hold(self, world,
                                                                             client):
        from modules.nsot import console_ztp as Z
        from modules.nsot import device_ops
        rec = {"id": "20261023T000000000000Z-" + "a" * 32, "kind": O.KIND, "list": LIST,
               "device_id": world.dev["id"], "device": "edge1", "outcome": "running",
               "started_at": 1.0, "at": "2026-10-23T00:00:00Z"}
        Z.record(LIST, rec)
        with device_ops.hold(LIST, "edge1", O.OP, PERSON):
            device_ops.note("onboard: kick-start")
            before = _untouched(world)
            html = _text(client.get(f"/v2/onboard/oob/run?list={LIST}&device=edge1"))
            # Drawn from the hold: the step is the run's, and the page reached nothing.
            assert device_ops.holder(LIST, "edge1")["progress"]["step"] == "onboard: kick-start"
            assert _untouched(world) == before
        assert 'aria-busy="true"' in html and "Safe to leave this page" in html
        assert 'class="run-step run-step-running" data-step="kickstart"' in html


# ── In progress (board D) ─────────────────────────────────────────────────────────────────

class TestInProgress:
    def test_a_console_run_s_row_opens_its_stepper(self, world, client):
        from modules.nsot import device_ops
        with device_ops.hold(LIST, "edge1", O.OP, PERSON):
            device_ops.note("onboard: copy")
            chip = _text(client.get("/operations/in_flight", headers={"HX-Request": "true"}))
            panel = _text(client.get("/operations/in_flight?view=panel",
                                     headers={"HX-Request": "true"}))
        link = (f'href="/v2/onboard/oob/run?list={LIST}&amp;device=edge1">Open its '
                "stepper</a>")
        for html in (chip, panel):
            assert link in html
            assert "Out-of-band onboarding" in html
            assert "Copy the bootstrap: the bootstrap copied from" in html
        assert 'id="h-ip-panel"' in panel

    @pytest.mark.parametrize("devices, rows", [(("edge1",), 1), (("edge1", "edge2"), 3)])
    def test_a_job_holding_one_device_is_one_row(self, world, devices, rows):
        """C4531: a console run's job and the hold it takes were two rows. A job holding ONE
        device is its hold's row; one holding several keeps its own row too, the whole run."""
        import contextlib
        import threading

        from modules import in_flight
        from modules.nsot import capture_job, device_ops

        go, held = threading.Event(), threading.Event()

        def work(_job_id):
            with contextlib.ExitStack() as stack:
                for d in devices:
                    stack.enter_context(device_ops.hold(LIST, d, O.OP, PERSON))
                held.set()
                go.wait(20)
            return Z.job_end({"id": "r", "kind": Z.KIND_ONBOARD, "outcome": "done"})

        job = capture_job.start(LIST, "out-of-band onboarding of edge1", PERSON, work,
                                kind="console onboard", announce_keys=Z.ANNOUNCE_KEYS,
                                announcer=Z.ANNOUNCER,
                                page=f"/v2/onboard/oob/run?list={LIST}&device=edge1&run=r"
                                     "&job={job}")
        try:
            assert held.wait(10)
            mine = [r for r in in_flight.chip([LIST], "")["running"]
                    if r.get("device") in devices
                    or r.get("device") == "out-of-band onboarding of edge1"]
            assert len(mine) == rows, mine
        finally:
            go.set()
            capture_job.wait(job, 20)

    def test_nothing_running_draws_no_panel(self, world, client, monkeypatch):
        # This process's job registry may hold another test's job: nothing runs here.
        monkeypatch.setattr("modules.op_progress.running", lambda now=None: [])
        monkeypatch.setattr("modules.nsot.capture_job.card_jobs", lambda now=None: [])
        panel = _text(client.get("/operations/in_flight?view=panel",
                                 headers={"HX-Request": "true"}))
        assert 'id="h-ip-panel"' not in panel

    def test_devices_asks_for_its_in_progress_list_live(self, client, monkeypatch):
        calls = _reads_counted(monkeypatch)
        html = _text(client.get("/v2/devices"))
        assert "ssh" not in calls, "drawing Devices opened a device session"
        assert ('id="ip-panel" hx-get="/operations/in_flight?view=panel" hx-trigger="load, '
                "nmas:in_progress from:body, nmas:device_holds from:body, nmas:device_progress "
                'from:body"') in html


# ── C1591 and C1595 ───────────────────────────────────────────────────────────────────────

class TestTheFingerprintAndLeaving:
    def test_console_servers_draws_the_whole_fingerprint_and_its_type(self, world, client,
                                                                      monkeypatch):
        world.set_port(driver="command_bridge", host="192.0.2.30", ssh_port=22,
                       container="edge-a", credential_ref="console-bridge", tcp_port=None)
        monkeypatch.setattr("modules.host_keys.held", lambda ip: {
            "type": "ssh-ed25519", "fingerprint": FINGERPRINT})
        before = _untouched(world)
        html = _text(client.get("/v2/settings/installation?tab=console"))
        assert _untouched(world) == before, "drawing Console servers reached the console"
        row = html.split(f'id="cs-port-{world.sport["id"]}"')[1].split("</tr>")[0]
        assert f'ssh-ed25519 <span class="fp" data-fingerprint>{FINGERPRINT}</span>' in row
        assert "…" not in row.split("data-fingerprint>")[1].split("</span>")[0]

    def test_the_console_card_running_says_leaving_is_safe(self):
        import app as nmas
        from flask import render_template
        c = {"step": "survey", "state": "running", "list_name": LIST, "device_id": 3,
             "hostname": "edge1", "run": "r", "job": "j", "steps": [], "add": False}
        with nmas.app.test_request_context("/"):
            html = render_template("v2/_console_ztp.html", c=c)
        assert '<strong>Safe to leave this page: the run continues.</strong>' in html
        assert "/v2/onboard/oob/run?list=" in html
