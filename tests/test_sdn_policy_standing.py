"""A committed SDN policy as one thing on its switch (C1913, `modules/sdn/policy_standing.py`):
Withdraw… ends it whole, Put back… restores what its switch lost, and SDN › Policies and Needs
attention say when part of it is missing. Through the real routes, on
tests/test_sdn_policy_intent.py's Lab 9 world (FakeRyu behind the real Ryu driver)."""
import json
import time

import pytest

from modules.sdn import flow_intent as F
from modules.sdn import policy_intent as PI
from modules.sdn import policy_standing as PS
from modules.sdn.reapply import CONFIRM_WINDOW_S
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture
from tests.test_sdn_policies_v2 import _draft, _text, fields, ui  # noqa: F401 - the fixture
from tests.test_sdn_policy_intent import CONN, NET, OVS1, answer, lab, rule  # noqa: F401


def commit(ui, *a, **kw) -> dict:  # noqa: F811
    """A policy drafted, previewed and sent through the routes: as `committed` lists it."""
    before = {p["id"] for p in PI.committed(NET)["policies"]}
    ui.answer = answer(rule(*a, **kw))
    html = _text(_draft(ui, f"{a[0].replace('_', ' ')} {a[1]} to {a[2]}"))
    card = _text(ui.client.post("/v2/sdn/policies/preview", data=fields(html)))
    done = _text(ui.client.post("/v2/sdn/policies/confirm", data=fields(card)))
    assert "Done, verified" in done, done[:900]
    (made,) = [p for p in PI.committed(NET)["policies"] if p["id"] not in before]
    ui.fake.writes.clear()
    return made


def press(ui, pid, what):  # noqa: F811
    r = ui.client.post("/v2/sdn/policies/committed/preview",
                       data={"list": NET, "policy": pid, "what": what})
    return r, _text(r)


def send(ui, card):  # noqa: F811
    r = ui.client.post("/v2/sdn/policies/committed/confirm", data=fields(card))
    return r, _text(r)


def lose(ui, policy, n=1):  # noqa: F811
    """The switch lost the first *n* of *policy*'s flows, as a restart drops them."""
    gone = [f["cookie"] for f in policy["flows"][:n]]
    ui.fake.table[OVS1] = [f for f in ui.fake.table[OVS1] if f.get("cookie") not in gone]
    return gone


def cookies(ui):  # noqa: F811
    return {f.get("cookie") for f in ui.fake.table[OVS1]}


def stored(monkeypatch, *records, meters=()):
    """The SDN reader's stored read, its one switch judged *records* and *meters*."""
    from modules import reader_job

    value = {"controllers": [{"name": CONN, "state": "read", "read_at": "2026-12-20T00:00:00Z",
                              "switches": [{"dpid": OVS1, "dpid_hex": "0" * 15 + "1",
                                            "name": "ovs1", "records": list(records),
                                            "meter_records": list(meters)}]}]}
    got = {"state": "read", "doc": {"last_good": {"value": value,
                                                  "value_at": "2026-12-20T00:00:00Z"}}}
    monkeypatch.setattr(reader_job, "read_cached_for", lambda name, network: got)
    return value


def missing(policy, i=0, **kw):
    f = policy["flows"][i]
    return dict({"cookie": f["cookie"], "cookie_hex": F.cookie_hex(f["cookie"]),
                 "state": "missing", "response": f["response"], "expires_at": None}, **kw)


class TestWithdraw:
    def test_it_removes_exactly_the_policy_s_flows_and_leaves_the_rest(self, ui):  # noqa: F811
        keep = commit(ui, "block", "h1", "web-2", "tcp", 22)
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        r, card = press(ui, pol["id"], "withdraw")
        assert r.status_code == 200 and ui.fake.writes == [], card[:600]
        assert "Ends the policy: 2 flows removed" in card and "Send 2 requests to" in card
        assert "<h3>Withdraw this policy</h3>" in card
        assert f"<strong>{pol['words']}.</strong>" in card
        r, out = send(ui, card)
        assert r.status_code == 200 and "Done, verified" in out, out[:900]
        assert {p for p, _b in ui.fake.writes} == {"/stats/flowentry/delete_strict"}
        assert not cookies(ui) & {f["cookie"] for f in pol["flows"]}
        assert cookies(ui) >= {f["cookie"] for f in keep["flows"]}
        assert [p["id"] for p in PI.committed(NET)["policies"]] == [keep["id"]]

    def test_a_rate_limit_s_meter_goes_with_it(self, ui):  # noqa: F811
        pol = commit(ui, "rate_limit", "h1", "web-2", rate=1000)
        assert len(F.meters(NET)["meters"]) == 1 and ui.fake.meter[OVS1]
        _r, card = press(ui, pol["id"], "withdraw")
        _r, out = send(ui, card)
        assert "Done, verified" in out, out[:900]
        assert F.meters(NET)["meters"] == [] and not ui.fake.meter[OVS1]
        assert F.intent(NET)["flows"] == []

    def test_a_policy_the_switch_lost_is_ended_too(self, ui):  # noqa: F811
        """A permanent policy whose flows a restart dropped could be neither removed (no flow
        to remove) nor ended: it stood as committed for good."""
        pol = commit(ui, "rate_limit", "h1", "web-2", rate=1000)
        lose(ui, pol, len(pol["flows"]))
        ui.fake.meter[OVS1] = {}
        _r, card = press(ui, pol["id"], "withdraw")
        assert "already gone from the switch" in card, card[:900]
        _r, out = send(ui, card)
        assert "Done, verified" in out, out[:900]
        assert PI.committed(NET)["policies"] == [] and F.meters(NET)["meters"] == []

    def test_a_failure_puts_back_what_was_there_and_the_policy_stands(self, ui):  # noqa: F811
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        (gone,) = lose(ui, pol)
        left = cookies(ui)
        _r, card = press(ui, pol["id"], "withdraw")
        ui.fake.ignore.add("/stats/flowentry/delete_strict")
        _r, out = send(ui, card)
        assert "Rolled back" in out and "nothing to undo" in out, out[:1500]
        assert cookies(ui) == left and gone not in left
        assert [p["id"] for p in PI.committed(NET)["policies"]] == [pol["id"]]


class TestPutBack:
    def test_exactly_the_missing_flow_is_put_back_and_its_record_stands(self, ui):  # noqa: F811
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        had, records = cookies(ui), F.intent(NET)["flows"]
        (gone,) = lose(ui, pol)
        _r, card = press(ui, pol["id"], "put_back")
        assert "Puts back 1 flow missing, as recorded, with no end" in card, card[:900]
        assert "<h3>Put this policy back</h3>" in card
        assert f"<strong>{pol['words']}.</strong>" in card
        _r, out = send(ui, card)
        assert "Done, verified" in out, out[:900]
        ((path, body),) = ui.fake.writes
        assert path == "/stats/flowentry/add" and json.loads(body)["cookie"] == gone
        assert cookies(ui) == had and F.intent(NET)["flows"] == records

    def test_a_policy_with_an_end_never_outlives_it(self, ui):  # noqa: F811
        pol = commit(ui, "block", "h1", "web-2", "udp", 5001, duration=600)
        lose(ui, pol)
        at = pol["flows"][0]["installed_at"]
        got = PS.preview(NET, pol["id"], "put_back", driver=ui.driver,
                         now=at + 100)
        (change,) = got["ask"]["changes"]
        assert change["flow"]["hard_timeout"] == 500 - CONFIRM_WINDOW_S
        kw = {"actor": "ana@example.com", "actor_verified": "access", "sleep": lambda s: None,
              "driver": ui.driver}
        late = PS.confirm(NET, got["ask"], got["plan"]["hash"], now=lambda: at + 200, **kw)
        assert late["outcome"] == "refused" and "would outlive it" in late["error"]
        assert ui.fake.writes == []
        done = PS.confirm(NET, got["ask"], got["plan"]["hash"], now=lambda: at + 130, **kw)
        assert done["outcome"] == "verified", done["error"]
        none = PS.build(NET, pol["id"], "put_back", now=at + 550)
        assert not none["ok"]

    def test_with_nothing_missing_it_is_refused(self, ui):  # noqa: F811
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        r, card = press(ui, pol["id"], "put_back")
        assert r.status_code == 409 and "nothing to put back" in card
        assert ui.fake.writes == []


class TestTheConfirmIsHeldToTheRecords:
    def test_a_carried_operation_that_is_not_the_policy_s_sends_nothing(self, ui):  # noqa: F811
        keep = commit(ui, "block", "h1", "web-2", "tcp", 22)
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        _r, card = press(ui, pol["id"], "withdraw")
        f = fields(card)
        ask = json.loads(f["ask"])
        other = keep["flows"][0]
        ask["changes"][0]["target"] = {k: other[k] for k in ("table_id", "priority", "cookie",
                                                             "match")}
        r = ui.client.post("/v2/sdn/policies/committed/confirm",
                           data=dict(f, ask=json.dumps(ask)))
        assert r.status_code == 409 and "are not what this policy needs now" in _text(r)
        r = ui.client.post("/v2/sdn/policies/committed/confirm",
                           data=dict(f, ask=json.dumps({"changes": []})))
        assert r.status_code == 409 and "names no committed policy" in _text(r)
        assert ui.fake.writes == [] and len(PI.committed(NET)["policies"]) == 2

    @pytest.mark.parametrize("pid,what,said", [
        ("pol-none", "withdraw", "no policy pol-none is committed"),
        ("", "erase", "withdrawn or put back, not")])
    def test_a_press_naming_no_policy_or_no_operation_is_refused(self, ui, pid,  # noqa: F811
                                                                 what, said):
        r, card = press(ui, pid, what)
        assert r.status_code == 409 and said in card and ui.fake.writes == []


class TestItIsSeen:
    def test_the_tab_says_what_is_missing_and_offers_put_back(self, ui,  # noqa: F811
                                                              monkeypatch):
        from modules import sdn_policies_page as page
        whole = commit(ui, "block", "h1", "web-2", "tcp", 22)
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        stored(monkeypatch, missing(pol))
        rows = {r["id"]: r["lost"] for r in page.policies_view(NET)["committed"]["rows"]}
        assert rows == {whole["id"]: None, pol["id"]: {
            "missing_words": "1 flow", "as_of": "2026-12-20T00:00:00Z"}}
        html = _text(ui.client.get(f"/v2/sdn/policies?list={NET}"))
        assert html.count('value="withdraw"') == 2 and html.count('value="put_back"') == 1
        assert html.index(f'data-key="{pol["id"]}"') < html.index('value="put_back"')

    def test_a_part_past_its_end_or_a_response_s_is_no_policy_s_loss(self, ui,  # noqa: F811
                                                                     monkeypatch):
        pol = commit(ui, "block", "h1", "web-2", "udp", 5001, duration=600)
        now = time.time()
        value = stored(monkeypatch, missing(pol, expires_at=now - 1),
                       missing(pol, response={"kind": "response", "operation": "o"}),
                       missing(pol, state="not_judged"))
        assert PS.not_in_force(value, now) == []
        value = stored(monkeypatch, missing(pol, expires_at=now + 60),
                       meters=[{"meter_id": 7, "state": "missing", "expires_at": None,
                                "response": pol["flows"][0]["response"]}])
        (x,) = PS.not_in_force(value, now)
        assert (x["id"], x["missing_words"]) == (pol["id"], "1 flow and meter 7")

    def test_needs_attention_has_one_row_per_policy_with_its_action(self, ui,  # noqa: F811
                                                                    monkeypatch):
        from modules import attention, reader_job
        pol = commit(ui, "allow", "h1", "web-1", "tcp", 80)
        stored(monkeypatch, missing(pol), missing(pol, 1))
        got = attention.sdn_mitigation_source(
            found={NET: reader_job.read_cached_for("", NET)})
        (row,) = got["rows"]
        assert row["kind"] == "policy_lost" and row["level"] == "warning"
        assert "2 flows missing" in row["what"] and pol["words"] in row["what"]
        assert row["action"]["href"] == f"/v2/sdn/policies?list={NET}"
        stored(monkeypatch)
        assert attention.sdn_mitigation_source(
            found={NET: reader_job.read_cached_for("", NET)})["rows"] == []
