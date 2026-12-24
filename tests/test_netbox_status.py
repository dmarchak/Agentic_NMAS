"""C4422: Set status… sets a device's NetBox status, from its page's NetBox tab and from a plan
the assistant proposes and a person approves (the operator, 2026-12-01: "we need a way for
Mercury and the AI assistant to at least update netbox statuses").

Through the real app (test_netbox_v2's `networks` and `nb`: Branch holds r9), NetBox the
in-memory fake (`tests/fake_netbox.py`), as Free's tests run (tests/test_free_held_address.py).
Everything from the routes to the fake is the real code: the preview job, the confirm bound to
its one-shot token, the write gate, the modification record and the read-back. A plan's step is
run by `plan_engine`'s own preview and apply.
"""

import json
import re

import pytest

from tests.test_netbox_v2 import _post, nb  # noqa: F401 (the fixture)
from tests.test_settings_v2 import networks  # noqa: F401 (the fixture: a temporary store)


def _read_netbox():
    """The netbox-lag reader's one run, as its schedule and a NetBox write's wake would: the
    device's NetBox tab draws the record it stored (C3166), into the test's own store."""
    from modules import reader_job
    from modules.readers import netbox_lag
    doc = reader_job.run_once(netbox_lag.READER, announce=None)
    assert doc["last_attempt"]["ok"], doc["last_attempt"]


@pytest.fixture
def rec(nb, monkeypatch):  # noqa: F811
    """NetBox holds r9 (Active) and another device; the switch is off until a case turns it."""
    import modules.netbox_client as nbc
    from tests.fake_netbox import FakeNetBox

    fake = FakeNetBox()
    monkeypatch.setattr(nbc, "_session_from_config", lambda cfg: fake)
    monkeypatch.setattr(nbc, "_managed_tag_ids", {})
    r9 = fake.seed("dcim/devices", {"name": "r9", "status": {"value": "active",
                                                             "label": "Active"}})
    fake.seed("dcim/devices", {"name": "x1", "status": {"value": "active"}})
    return dict(nb, fake=fake, r9=r9)


def _flat(html):
    return re.sub(r"\s+", " ", html).replace("&#39;", "'")


def _status_card(networks, status="offline", device="r9"):  # noqa: F811
    r, card = _post(networks, "/v2/netbox/preview", {"operation": "status", "list": "Branch",
                                                     "device": device, "status": status})
    m = re.search(r'/v2/netbox/job/([0-9a-f]{32})', card)
    if not m:
        return r, None, _flat(card)
    job = m.group(1)
    return r, job, _flat(networks["client"].get(f"/v2/netbox/job/{job}").get_data(as_text=True))


def _confirm(networks, job, **data):  # noqa: F811
    r, html = _post(networks, f"/v2/netbox/job/{job}/confirm", data)
    return r, _flat(html)


def _wrote_nothing(fake):
    return not (fake.posts or fake.patches or fake.deletes)


class TestTheTab:
    def test_the_netbox_tab_offers_set_status_with_netbox_s_statuses(self, networks, rec,
                                                                       reader_stores_in_tmp):
        _read_netbox()
        html = _flat(networks["client"].get("/v2/device/r9/netbox?list=Branch")
                     .get_data(as_text=True))
        assert 'name="operation" value="status"' in html, html[html.find('id="netbox"'):][:2000]
        form = html.split('name="operation" value="status"')[1].split("</form>")[0]
        assert '<input type="hidden" name="device" value="r9">' in form
        assert '<option value="active" selected>Active</option>' in form, form
        for value in ("offline", "planned", "staged", "failed", "inventory"):
            assert f'<option value="{value}">' in form, value
        # Decommissioning is Retire's (C4444): never offered here.
        assert 'value="decommissioning"' not in form, form
        assert '<span class="op-idle">Set status…</span>' in form
        # Pressed: the form's own fields, Offline chosen, post to its own action and draw the
        # preview card in the tab's job slot.
        action = re.search(r'hx-post="([^"]+)"', html.split('value="status"')[0]
                           .rsplit('<form', 1)[1]).group(1)
        fields = dict(re.findall(r'<input type="hidden" name="([a-z]+)" value="([^"]*)"',
                                 form))
        r, card = _post(networks, action, dict(fields, operation="status", status="offline"))
        job = re.search(r'/v2/netbox/job/([0-9a-f]{32})', card).group(1)
        drawn = _flat(networks["client"].get(f"/v2/netbox/job/{job}").get_data(as_text=True))
        assert "Set r9's NetBox status from Active to Offline" in drawn, drawn[:2000]
        assert _wrote_nothing(rec["fake"])


class TestThePreview:
    def test_it_names_the_write_and_writes_nothing(self, networks, rec):
        r, job, card = _status_card(networks)
        assert r.status_code == 200 and job, card[:2000]
        rid = rec["r9"]["id"]
        assert f"Set r9's NetBox status from Active to Offline (NetBox device {rid})." in card
        assert f"update dcim/devices #{rid} r9: status active -&gt; offline" in card, card[:3000]
        assert '<span class="op-idle">Set status</span>' in card
        assert _wrote_nothing(rec["fake"])

    @pytest.mark.parametrize("status,device,words", [
        ("offline", "nope", "Branch's inventory holds no device named 'nope'"),
        ("active", "r9", "is Active already: nothing to write"),
    ])
    def test_a_device_the_inventory_lacks_or_a_status_held_already_is_refused(
            self, networks, rec, status, device, words):
        _r, _job, card = _status_card(networks, status=status, device=device)
        assert words in card, card[:3000]
        assert _wrote_nothing(rec["fake"])

    def test_a_status_netbox_does_not_name_is_refused_at_the_route(self, networks, rec):
        r, job, card = _status_card(networks, status="drained")
        assert r.status_code == 400 and job is None
        assert "Set status needs a device and one of NetBox's statuses" in card

    def test_a_device_netbox_does_not_hold_is_refused(self, networks, rec):
        rec["fake"].objects("dcim/devices").remove(rec["r9"])
        _r, _job, card = _status_card(networks)
        assert "NetBox holds no device named r9" in card, card[:3000]


class TestTheConfirm:
    def test_it_writes_the_status_alone_through_the_gate_and_reads_back(self, networks, rec):
        from modules import netbox_guard as guard
        from modules import netbox_jobs
        from tests.conftest import TEST_PERSON
        fake, r9 = rec["fake"], rec["r9"]
        _r, job, _card = _status_card(networks)
        r, html = _confirm(networks, job, permit_writes="on")
        assert r.status_code == 200, html[:3000]
        assert fake.patches == [("dcim/devices", r9["id"], {"status": "offline"})]
        assert not fake.posts and not fake.deletes
        assert "r9's NetBox status is Offline (was Active), read back from NetBox." in html
        record = netbox_jobs.read(job)
        assert record["actor"] == TEST_PERSON and record["state"] == "imported"
        assert record["status_record"]["now"] == "offline"
        modified = json.dumps(guard.read_modified()[0])
        assert str(r9["id"]) in modified and "status" in modified, modified[:2000]

    def test_writes_off_and_not_permitted_is_refused_and_nothing_written(self, networks, rec):
        _r, job, _card = _status_card(networks)
        r, html = _confirm(networks, job)
        assert r.status_code == 403 and "NetBox writes are off for every network" in html
        assert _wrote_nothing(rec["fake"])

    def test_a_status_a_person_changed_since_the_preview_is_refused(self, networks, rec):
        _r, job, _card = _status_card(networks)
        rec["r9"]["status"] = {"value": "failed"}
        r, html = _confirm(networks, job, permit_writes="on")
        assert r.status_code == 409, html[:3000]
        assert "r9's NetBox record changed since the preview" in html
        assert "its status now failed" in html
        assert _wrote_nothing(rec["fake"])

    def test_a_non_person_is_refused(self, networks, rec, monkeypatch):
        from modules import identity
        _r, job, _card = _status_card(networks)
        svc = identity.Identity(actor="service:abc.access", kind="service",
                                service_id="abc.access", verified=True, outcome="ok",
                                peer="198.51.100.7", peer_trusted=True, header_present=True, verification="access")
        monkeypatch.setattr(identity, "identify", lambda _r: svc)
        r = networks["client"].post(f"/v2/netbox/job/{job}/confirm",
                                    data={"permit_writes": "on"},
                                    headers={"HX-Request": "true"})
        assert r.status_code == 403
        assert _wrote_nothing(rec["fake"])

    def test_a_confirm_is_used_once(self, networks, rec):
        _r, job, _card = _status_card(networks)
        assert _confirm(networks, job, permit_writes="on")[0].status_code == 200
        r, html = _confirm(networks, job, permit_writes="on")
        assert r.status_code == 409 and "not one ready to confirm" in html


class TestThePlanStep:
    """The assistant's path: a change's step ``netbox-status``, previewed by its own step kind
    and applied by the same write the tab's confirm makes."""

    def test_a_change_admits_it_and_the_assistant_is_told_its_parameters(self):
        from modules import plan_engine as E
        assert "netbox-status" in E.CHANGE_ADMITTED
        told = {o["operation"]: o for o in E.change_operations()}["netbox-status"]
        assert [p["name"] for p in told["params"]] == ["device", "status"]
        assert "netbox" in E.ANNOUNCE_KEYS

    def test_its_preview_reads_the_record_and_its_apply_writes_and_reads_back(self, networks,
                                                                              rec):
        from modules import plan_engine as E
        kind = E.STEP_KINDS["netbox-status"]
        rec["switch"]["on"] = True
        p = {"device": "r9", "status": "offline"}
        pv = kind.preview("Branch", p)
        assert pv["ok"] and pv["drawn"]["title"] == "r9 in NetBox: status Active → Offline", pv
        assert _wrote_nothing(rec["fake"])
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="drain")
        assert got["ok"] and got["receipt"]["read_back"] == "offline", got
        assert rec["fake"].patches == [("dcim/devices", rec["r9"]["id"], {"status": "offline"})]

    @pytest.mark.parametrize("proposed, said", [
        ({"source": "ai", "for": "person:b@example.com", "call": "c1"},
         "plan run run-7 (the AI, requested by person:b@example.com · approved by "
         "person:a@example.com), approved by its hash"),
        (None, "plan run run-7 (approved by person:a@example.com), approved by its hash")])
    def test_its_record_names_the_plan_and_who_asked_for_it(self, networks, rec, proposed,
                                                             said):
        """C3698: the modification record keeps words, not fields, so its authority says the
        plan run and, for a plan the AI proposed, who asked; the actor stays the approver."""
        from modules import netbox_guard
        from modules import plan_engine as E
        kind = E.STEP_KINDS["netbox-status"]
        assert kind.names_plan
        rec["switch"]["on"] = True
        p = {"device": "r9", "status": "offline"}
        pv = kind.preview("Branch", p)
        plan = E.plan_step(dict({"id": "run-7", "title": "Drain r9"},
                                **({"proposed": proposed} if proposed else {})), 1)
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="drain",
                         plan=plan)
        assert got["ok"], got
        data, why = netbox_guard.read_modified()
        assert why is None
        (entry,) = [e for slug in data.values() for rows in slug.values() for e in rows]
        assert entry["actor"] == "person:a@example.com"
        assert entry["authority"] == f"{said}: set r9's NetBox status to offline (drain)"

    def test_a_plan_never_turns_writes_on(self, networks, rec):
        from modules import plan_engine as E
        got = E.STEP_KINDS["netbox-status"].preview("Branch", {"device": "r9",
                                                               "status": "offline"})
        assert not got["ok"] and "a plan never turns them on" in got["refused"], got

    def test_a_record_that_moved_after_approval_is_not_written(self, networks, rec):
        from modules import plan_engine as E
        kind = E.STEP_KINDS["netbox-status"]
        rec["switch"]["on"] = True
        p = {"device": "r9", "status": "offline"}
        pv = kind.preview("Branch", p)
        rec["r9"]["status"] = {"value": "staged"}
        got = kind.apply("Branch", p, pv["hash"], actor="person:a@example.com", reason="")
        assert not got["ok"] and got["outcome"] == "moved", got
        assert "moved since the plan was approved" in got["words"]
        assert _wrote_nothing(rec["fake"])

    def test_the_tab_and_the_plan_share_one_write(self, networks, rec, monkeypatch):
        """The plan's step writes through `netbox_ops.write_status`, the tab's own write: run,
        not read from its source (the step's apply now hands it to the NetBox steps' one
        writer, `plan_engine._netbox_write_step`)."""
        import inspect

        from modules import netbox_ops, plan_engine
        assert "write_status(" in inspect.getsource(netbox_ops.set_status)
        real, called = netbox_ops.write_status, []
        monkeypatch.setattr(netbox_ops, "write_status", lambda *a: called.append(a[2])
                            or real(*a))
        kind = plan_engine.STEP_KINDS["netbox-status"]
        rec["switch"]["on"] = True
        p = {"device": "r9", "status": "offline"}
        got = kind.apply("Branch", p, kind.preview("Branch", p)["hash"],
                         actor="person:a@example.com", reason="drain")
        assert got["ok"] and called == ["person:a@example.com"], got


class TestStatusesWithAMeaning:
    """C4444 (the independent review of 2026-12-02): Mercury gives two statuses a meaning, so
    Set status, the tab's and the plan step's one path (`status_facts`), never writes them:
    Decommissioning reads as retired (Free… unassigns a Decommissioning holder's addresses, an
    import skips its record), and a status the network's own NetBox inventory filter excludes
    takes the device out of the inventory, where nothing could set it back."""

    def test_decommissioning_is_retires_and_nothing_is_written(self, networks, rec):
        _r, job, card = _status_card(networks, status="decommissioning")
        assert job is None and "Decommissioning is Retire's" in card, card[:3000]
        assert _wrote_nothing(rec["fake"])

    def test_a_status_the_inventorys_own_filter_excludes_is_refused(self, networks, rec,
                                                                     monkeypatch):
        from modules.inventory import source_config

        loaded = dict(source_config.DEFAULT_CONFIG,
                      filters={"site": "", "role": "", "tag": "", "status": "active"})
        monkeypatch.setattr(source_config, "is_netbox_sourced", lambda name: True)
        monkeypatch.setattr(source_config, "load", lambda name: dict(loaded))
        _r, job, card = _status_card(networks, status="offline")
        assert job is None, card[:3000]
        assert ("Branch's inventory reads only NetBox devices whose status is active (its "
                "filter): Offline would take r9 out of the inventory") in card, card[:3000]
        assert _wrote_nothing(rec["fake"])

    def test_with_no_filter_every_settable_status_is_previewed(self, networks, rec):
        """The control: the default filter is empty (source_config), so Offline previews."""
        _r, job, card = _status_card(networks, status="offline")
        assert job and "Set r9's NetBox status from Active to Offline" in card, card[:3000]

    def test_the_plan_step_refuses_decommissioning_by_name(self):
        from modules import plan_engine

        assert plan_engine._netbox_status_refusal("decommissioning") == \
            "Decommissioning is Retire's, never a plan's"
        assert plan_engine._netbox_status_refusal("offline") == ""
        assert plan_engine._netbox_status_refusal("drained") == "not one of NetBox's statuses"
