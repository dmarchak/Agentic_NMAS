"""C3177 (the operator, 2026-11-12: "Every operation row in History (device and fleet) has "Open
the card" ... Same pattern for every operation."): a deploy's, a restore's, a reload's and a
Verify again's History row opens that run's own result card on its device's page, drawn from its
record (the receipt, the reload's row) once no job holds it.

Through the real routes over the deploy, restore and reload tests' own labs; Mercury restarting
is its jobs forgotten. No device, no network.
"""
import json
import re
from html import unescape

import pytest

from tests.test_device_deploy_v2 import _get, _reasons, _spy, _vals, deploy  # noqa: F401
from tests.test_device_restore_v2 import _reason, _spy as _restore_spy, history  # noqa: F401
from tests.test_history_cards import card_href, rows
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests import test_reload_v2 as RL
from tests.test_reload_v2 import run_lab  # noqa: F401


def _restarted(monkeypatch):
    from modules import deploy_job
    from modules.nsot import capture_job
    monkeypatch.setattr(capture_job, "_jobs", {})
    monkeypatch.setattr(deploy_job, "_progress", {})


def _rows(world, kind):
    return rows(world["client"].get("/v2/device/r2/history?list=Lab").get_data(as_text=True),
                kind)


def _card(world, href):
    """The card *href* draws in the tab's place, or "" when the tab is drawn as usual."""
    body = unescape(world["client"].get(href).get_data(as_text=True))
    body = body[body.index('id="tab-body"'):]
    return body if 'id="device-op"' in body else ""


def _deployed(world, monkeypatch, **spy):
    from modules.nsot import capture_job
    sent = []
    _spy(monkeypatch, sent_hash=sent, **spy)
    _r, card = _get(world, "/v2/device/r2/deploy?" + _reasons()[1:])
    vals = _vals(card)
    sent.append(vals["command_hash"])
    r = world["client"].post("/v2/device/r2/deploy/confirm", data=vals)
    job = re.search(r"/deploy/job/([0-9a-f]+)", r.get_data(as_text=True)).group(1)
    assert capture_job.wait(job, 20)
    live = unescape(_get(world, f"/v2/device/r2/deploy/job/{job}")[1])
    _restarted(monkeypatch)
    return live


def _said(card):
    """What happened, as the card's own section says it."""
    part = re.search(r"<h3>What happened</h3>(.*?)</div></div>", card, re.S).group(1)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", part)).strip()


class TestADeploy:
    def test_its_row_opens_the_card_the_run_drew_from_its_receipt(self, deploy,  # noqa: F811
                                                                  monkeypatch):
        live = _deployed(deploy, monkeypatch)
        (row,) = _rows(deploy, "receipt")
        card = _card(deploy, card_href(row))
        assert "Deploy to r2" in card and _said(card) == _said(live), "the same words"
        assert "Your run, finished" in card
        banner = re.search(r'class="op-reopened">(.*?)</p>', card, re.S).group(1)
        assert "finished" in banner and "started" not in banner, "a receipt keeps no start"
        # This run committed no saved config (its lab records none): lines were sent, so it is
        # never green, and the card says what the receipt holds, never a tag it cannot know.
        assert 'class="op-card op-warn"' in card
        assert "Its receipt names no saved config commit. This card is its receipt." in card
        assert "snapshot" not in card and "NOT WRITTEN" not in card

    def test_a_receipt_with_its_commit_is_green_naming_it(self, deploy, monkeypatch):  # noqa: F811
        from modules.nsot import receipts
        _deployed(deploy, monkeypatch)
        rec = receipts.read("Lab", device="r2")["rows"][0]
        row = dict(rec, id="ab" * 8, golden_commit="c0ffee" + "0" * 34,
                   commit_state=receipts.COMMITTED)
        receipts.write("Lab", [row])
        card = _card(deploy, f"/v2/device/r2?list=Lab&result={row['id']}")
        assert 'class="op-card op-ok"' in card
        assert "Saved config commit c0ffee000000 records its capture." in card

    def test_a_rolled_back_one_offers_nothing_that_was_for_then(self, deploy,  # noqa: F811
                                                                monkeypatch):
        live = _deployed(deploy, monkeypatch, outcome="failed",
                         rollback={"state": "restored", "detail": "read back as it was"})
        assert 'data-next-acts="revert"' in live, "the run's own card offers it"
        card = _card(deploy, card_href(_rows(deploy, "receipt")[0]))
        assert "Rolled back" in card and "read back as it was" in card
        assert "data-next-acts" not in card and "What next" not in card

    def test_part_of_intent_is_named_as_itself(self, deploy, monkeypatch):  # noqa: F811
        from modules.nsot import receipts
        _deployed(deploy, monkeypatch)
        rec = receipts.read("Lab", device="r2")["rows"][0]
        receipts.write("Lab", [dict(rec, id="cd" * 8, scope="profile")])
        card = _card(deploy, f"/v2/device/r2?list=Lab&result={'cd' * 8}")
        assert "Monitoring profile apply to r2" in card and "Deploy to r2" not in card

    def test_a_heal_s_a_pending_one_s_and_another_device_s_open_none(self, deploy,  # noqa: F811
                                                                    monkeypatch):
        from modules.nsot import receipts
        _deployed(deploy, monkeypatch)
        rec = receipts.read("Lab", device="r2")["rows"][0]
        other = [dict(rec, id="1" * 16, actor_kind="policy"),
                 dict(rec, id="2" * 16, commit_state=receipts.PENDING),
                 dict(rec, id="3" * 16, device="r9"),
                 dict(rec, id="4" * 16, action="command_plan")]
        receipts.write("Lab", other)
        assert [bool(card_href(r)) for r in _rows(deploy, "receipt")].count(True) == 1
        for r in other:
            assert _card(deploy, f"/v2/device/r2?list=Lab&result={r['id']}") == "", r["id"]

    def test_receipts_that_cannot_be_read_are_not_a_run_that_is_not_there(self, deploy,  # noqa: F811
                                                                          monkeypatch):
        from modules.nsot import receipts
        _deployed(deploy, monkeypatch)
        rec = receipts.read("Lab", device="r2")["rows"][0]
        receipts.write("Lab", [dict(rec, id="5" * 16)])
        assert receipts.find("Lab", "r2", rec["id"])["id"] == rec["id"], "an older one too"
        assert receipts.find("Lab", "r2", "0" * 16) is None
        with open(receipts.path_for("Lab"), "a", encoding="utf-8") as fh:
            fh.write("{not json\n")
        with pytest.raises(OSError):
            receipts.find("Lab", "r2", rec["id"])


def test_a_restore_s_row_opens_its_card_naming_its_moment(history, monkeypatch):  # noqa: F811
    from modules.nsot import capture_job
    _restore_spy(monkeypatch)
    moment = history["middle"]
    _r, card = _get(history, f"/v2/device/r2/restore/preview?moment={moment}" + _reason())
    r = history["client"].post("/v2/device/r2/restore/confirm", data=_vals(card))
    job = re.search(r"/restore/job/([0-9a-f]+)", r.get_data(as_text=True)).group(1)
    assert capture_job.wait(job, 20)
    live = unescape(_get(history, f"/v2/device/r2/restore/job/{job}?moment={moment}")[1])
    _restarted(monkeypatch)
    (row,) = _rows(history, "receipt")
    card = _card(history, card_href(row))
    assert f"Re-apply {moment} to r2" in card and _said(card) == _said(live)


@pytest.fixture
def reloaded(run_lab, monkeypatch):  # noqa: F811
    """r2's reload, ended not verified, on a network its page resolves."""
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.device.load_saved_devices", lambda path=None: [
        {"hostname": "r2", "ip": "203.0.113.12", "device_type": "cisco_xe",
         "platform": "cisco_iosxe", "username": "admin"}])
    RL.TestVerifyAgain()._unverified(run_lab)
    return run_lab


class TestAReload:
    def test_each_row_opens_its_own_card_from_the_record(self, reloaded):
        from modules.nsot import reload_op
        clock = RL._Clock()
        reload_op.verify_again("Lab", "r2", actor="b@example.invalid",
                               reader=lambda d: RL._reads(reloaded), clock=clock,
                               verify_sleep=clock.sleep)
        repo = reload_op._repo("Lab")
        kept = reload_op.read_records(repo)
        newest, first = _rows(reloaded, "reload")
        card = _card(reloaded, card_href(first))
        assert "Reload r2" in card and "Back, not verified" in card
        assert "TCP connection to device failed" in card, "each step's own words"
        assert "What next" not in card, "Verify again has since run: not offered again"
        second = _card(reloaded, card_href(newest))
        assert "Verify r2 again" in second and 'class="op-card op-ok"' in second
        assert "b's run" in second
        assert reload_op.read_records(repo) == kept, "opening a card writes nothing"

    def test_its_name_is_the_same_for_every_reader_and_names_one_row(self, reloaded):
        from modules.nsot import reload_op
        repo = reload_op._repo("Lab")
        (row,) = reload_op.read_records(repo)["rows"]
        name = reload_op.record_id(row)
        assert re.fullmatch(r"reload-[0-9a-f]{16}", name)
        assert reload_op.record_id(json.loads(json.dumps(row))) == name
        assert reload_op.find(repo, "r2", name) == row
        assert reload_op.find(repo, "r3", name) is None, "another device's page"
        assert reload_op.record_id(dict(row, at="2026-01-01T00:00:00Z")) != name

    def test_an_unreadable_record_draws_the_page_as_usual(self, reloaded):
        from modules.nsot import reload_op
        (row,) = _rows(reloaded, "reload")
        href = card_href(row)
        with open(reload_op.records_path(reload_op._repo("Lab")), "a", encoding="utf-8") as fh:
            fh.write("{not json\n")
        with pytest.raises(OSError):
            reload_op.find(reload_op._repo("Lab"), "r2", "reload-" + "0" * 16)
        assert _card(reloaded, href) == ""
