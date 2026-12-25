"""C3177 (the operator, 2026-11-12: "Every operation row in History (device and fleet) has "Open
the card" ... Same pattern for every operation."): a deploy's, a restore's, a reload's, a
Verify again's and a credential rotation's History row opens that run's own result card on its
device's page, drawn from its record (the receipt, the reload's row, the rotation's rows) once no
job holds it.

Through the real routes over the deploy, restore, reload and persist tests' own labs; Mercury restarting
is its jobs forgotten. No device, no network.
"""
import json
import re
from html import unescape

import pytest

from tests.test_device_deploy_v2 import _get, _reasons, _spy, _vals, deploy  # noqa: F401
from tests.test_device_restore_v2 import _reason, _spy as _restore_spy, history  # noqa: F401
from tests.test_history_cards import card_href, rows
from tests.test_persist_screen import lab as creds_lab  # noqa: F401 (the fixture)
from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests import test_reload_v2 as RL
from tests.test_reload_v2 import run_lab  # noqa: F401
from tests.test_device_v2 import lab as page_lab  # noqa: F401 (the fixture: r3 in Lab)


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

    def test_c1104_the_row_names_the_commit_that_recorded_it_and_opens_its_change(
            self, reloaded):
        """C1104: the reload's record commit was drawn on no page (History leaves the record's
        commits to the reload's row, which named none). The commit carries the row's own id
        (`Reload-Record:`), and the row names that commit and opens its change."""
        import subprocess

        from modules.nsot import reload_op
        repo = reload_op._repo("Lab")
        (row,) = reload_op.read_records(repo)["rows"]
        sha, rid = subprocess.run(
            ["git", "-C", repo, "log", "-1",
             "--format=%H%x1f%(trailers:key=Reload-Record,valueonly)",
             "--", reload_op.RECORDS_REL], capture_output=True, text=True,
            check=True).stdout.strip().split("\x1f")
        assert rid.strip() == reload_op.record_id(row)
        page = unescape(reloaded["client"].get("/v2/device/r2/history?list=Lab")
                        .get_data(as_text=True))
        assert f"/v2/history/commit/{sha}" in page, "the reload's row names no commit"
        assert sha[:12] in page
        r = reloaded["client"].get(f"/v2/history/commit/{sha}")
        change = unescape(r.get_data(as_text=True))
        assert r.status_code == 200 and '"device": "r2"' in change, change[:600]
        assert reload_op.read_records(repo)["rows"] == [row], "opening its change writes nothing"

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


@pytest.fixture
def rotated(creds_lab, monkeypatch):  # noqa: F811
    """`run(...)`: a rotation of r2 through the real run, its two records written by the real
    `rotate()` and `persist()` over a device part that answers as told."""
    from modules.nsot import credential_rotation as cr
    from modules.nsot import rotate_op
    said = {}

    def rotate(list_name, hostname, **kw):
        verify = {"name": cr.VERIFY, "ok": said["state"] == cr.ROTATED_PENDING_PERSIST,
                  "detail": said["verify"]}
        steps = [{"name": "push", "ok": True, "detail": ""}, verify]
        if verify["ok"]:
            steps.append({"name": "commit", "ok": True, "detail": COMMIT})
        return {"device": hostname, "state": said["state"], "actor": kw.get("actor", ""),
                "steps": steps, "reason": said["verify"], "new_hash": "9 $9$s$h",
                "mgmt_ip": said["ip"], "username": "admin", "commit": {"commit": COMMIT}}

    def persist(result, **kw):
        ok = said["saved"] == "yes"
        result["persistence"] = [{"name": "device_startup_config", "ok": ok,
                                  "error": "" if ok else said["saved"]}]
        result["state"] = cr.ROTATED_PERSISTED if ok else cr.ROTATED_UNVERIFIED
        return result

    monkeypatch.setattr(cr, "_rotate", rotate)
    monkeypatch.setattr(cr, "_persist", persist)
    monkeypatch.setattr(cr, "platform_of", lambda l, h: "cisco_iosxe")
    monkeypatch.setattr(rotate_op, "_inventory_password", lambda l, h: said["password"])
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")

    def run(state=cr.ROTATED_PENDING_PERSIST, saved="yes", password="held", ip="192.0.2.12",
            verify="fresh login with the new credential", **kw):
        said.update(state=state, saved=saved, password=password, ip=ip, verify=verify)
        return rotate_op.run("Lab", "r2", actor=kw.pop("actor", "b@example.invalid"),
                             fingerprint="fp", **kw)
    return dict(creds_lab, run=run)


COMMIT = "abc1234def5600000000000000000000000000ff"


class TestARotation:
    @pytest.mark.parametrize("ip", ["192.0.2.12", "2001:db8::12"])
    def test_both_its_rows_open_its_one_card_said_of_then(self, rotated, ip):
        from modules.nsot import credential_rotation as cr
        rotated["run"](ip=ip)
        kept = cr.rotation_records()
        saved, took = _rows(rotated, "rotation")
        assert card_href(saved) == card_href(took), "one run, one card"
        card = _card(rotated, card_href(took))
        assert "Rotate r2" in card and 'class="op-card op-ok"' in card and "b's run" in card
        assert "the startup config was read back carrying it" in _said(card)
        assert "fresh login with the new credential" in _said(card)
        assert "Commit abc1234def56 records the new credential." in card
        assert "This card is its rotation record." in card
        # What it told the person who pressed it to do next was for then.
        assert "data-next-acts" not in card and "What next" not in card
        assert "Still true" not in card and "SAFE now" not in card
        assert "export it again" not in card.lower()
        assert cr.rotation_records() == kept, "opening a card writes nothing"

    @staticmethod
    def _kept():
        """The newest rotation's card and whose run it was, as its page is given them."""
        from modules import device_actions
        from modules.nsot import credential_rotation as cr
        from modules.nsot import listref

        run = [r for r in cr.rotation_runs(cr.rotation_records_as_known()) if r][-1]
        c, job = device_actions.kept_card(listref.resolve("Lab"), "r2", run["id"])
        assert c["kept"] and not (c["next"] or c["persist"] or c["export"] or c["not_watched"])
        return c, job

    def test_one_that_was_not_saved_is_never_green(self, rotated):
        rotated["run"](saved="the startup config does not carry it")
        c, _job = self._kept()
        assert c["level"] == "danger"
        assert "Its startup config was not shown to carry it" in c["summary"]
        assert c["did_not"] == ["persistence stopped at device_startup_config: "
                                "the startup config does not carry it"]
        assert "NOT SAFE TO REBOOT" not in c["summary"], "a later save may have settled it"

    def test_one_whose_save_never_ran_says_so(self, rotated):
        rotated["run"](password="")
        c, _job = self._kept()
        assert c["level"] == "warn" and c["did_not"] == []
        assert "This run did not save it to the startup config" in c["summary"]
        assert "Persist it now" not in c["summary"]

    def test_one_taken_back_names_why_and_no_commit(self, rotated):
        from modules.nsot import credential_rotation as cr
        rotated["run"](state=cr.REVERTED, verify="the login was refused")
        c, _job = self._kept()
        assert "the original was put back and proven" in c["summary"]
        assert c["verified"] == "the login was refused"
        assert c["record"].startswith("Its record names no commit.")

    def test_one_that_never_started_says_why_once(self, rotated):
        from modules.nsot import credential_rotation as cr
        cr.record_outcome("rotate", {"device": "r2", "state": cr.NOT_STARTED, "steps": [
            {"name": "device free", "ok": False, "detail": "r2 is held by a deploy"}]},
            list_name="Lab")
        c, _job = self._kept()
        assert c["summary"] == "Nothing was sent: r2 is held by a deploy." and c["verified"] == ""

    def test_a_scheduled_one_says_so(self, rotated):
        rotated["run"](via="scheduled rotation, policy set by Alex", actor="policy")
        c, job = self._kept()
        assert "It was a scheduled rotation, policy set by Alex." in c["record"]
        assert job["actor"] == "policy" and job["finished_at"]

    def test_a_device_s_own_save_is_no_rotation_s_and_ends_one(self, rotated):
        """A save after an unsaved rotation is its own row; a later persistence row is not read
        as that rotation's."""
        from modules.nsot import credential_rotation as cr
        rotated["run"](password="")
        cr.record_outcome("persist", {"device": "r2", "state": cr.SAVE_PERSISTED,
                                      "via": "device page"}, list_name="Lab")
        cr.record_outcome("persist", {"device": "r2", "state": cr.ROTATED_UNVERIFIED,
                                      "via": "device page"}, list_name="Lab")
        first, save, later = cr.rotation_runs(cr.rotation_records_as_known())
        assert first and save is None and later is None
        c, _job = self._kept()
        assert "This run did not save it" in c["summary"]

    def test_a_row_joins_only_its_own_run(self):
        """A persistence by another path, one after a rotation that was taken back, and a row
        the record corrects are no part of the run before them."""
        from modules.nsot import credential_rotation as cr

        def row(phase, state, via="device page", **kw):
            return dict({"device": "r2", "list": "Lab", "phase": phase, "state": state,
                         "via": via}, **kw)
        took = row("rotate", cr.ROTATED_PENDING_PERSIST)
        saved = row("persist", cr.ROTATED_PERSISTED)
        (a, b) = cr.rotation_runs([took, saved])
        assert a is b and a["persist"] is saved
        assert cr.rotation_runs([took, dict(saved, via="a host script")])[1] is None
        assert cr.rotation_runs([row("rotate", cr.REVERTED), saved])[1] is None
        assert cr.rotation_runs([took, dict(saved, exception={"finding": "C0"})])[1] is None
        assert cr.rotation_runs([dict(took, exception={"finding": "C0"}), saved]) == [None, None]
        assert cr.rotation_runs([row("recover", cr.ROTATED_PERSISTED)]) == [None]

    def test_another_device_s_another_network_s_and_an_unreadable_one_open_none(self, rotated,
                                                                                monkeypatch):
        from modules.nsot import credential_rotation as cr
        rotated["run"]()
        href = card_href(_rows(rotated, "rotation")[0])
        name = re.search(r"result=(rotation-[0-9a-f]{16})", href).group(1)
        assert cr.find_run("Lab", "r2", name)["id"] == name
        assert cr.find_run("Lab", "s9", name) is None and cr.find_run("Branch", "r2", name) is None
        assert cr.find_run("Lab", "r2", "rotation-" + "0" * 16) is None

        def unread():
            raise OSError("the record cannot be read")
        monkeypatch.setattr(cr, "rotation_records", unread)
        assert _card(rotated, href) == "", "the page as usual"


class TestAnOnboarding:
    """C3177's last: an onboarding Verify's row opens the result its pending page drew, from
    the onboarding record, on the device's own page once the device has one; on test_device_v2's
    page_lab (r3 in Lab's inventory), the run recorded by the real recorder."""

    @staticmethod
    def _verified(world, ip, ok=True, upto=None):
        from modules.nsot import onboard
        from tests.test_onboard_run_results import _steps
        steps = _steps(len(onboard.PHASE_TWO_STEPS) if ok else upto)
        rec = onboard.record_run(world["repo"], "verify", "Lab", "r3", "alex@example.com", {
            "ok": ok, "steps": steps, "mgmt_ip": ip, "promoted": ok,
            "reason": "" if ok else "the credential rotation was refused",
            "golden": {"commit": "abc1234def5678" if ok else ""},
            "verify": {"state": "answered", "credential_source": "one-time"}})
        assert rec["ok"], rec
        return rec["row"]

    def _row(self, world):
        from tests.test_device_v2 import _get as get
        return rows(get(world, "/v2/device/r3/history")[1], "onboarding")

    @pytest.mark.parametrize("ip", ["192.0.2.13", "2001:db8::13"])
    def test_its_verify_s_row_opens_the_result_its_pending_page_drew(self, page_lab, ip):  # noqa: F811
        from modules.nsot import onboard
        row = self._verified(page_lab, ip)
        kept = onboard.read_runs(page_lab["repo"])
        (drawn,) = self._row(page_lab)
        href = card_href(drawn)
        assert href and f"result={onboard.run_id(row)}" in href
        card = _card(page_lab, href)
        assert "Onboarding of r3" in card and 'class="op-card op-ok"' in card
        assert f"r3 is onboarded: reached at {ip}" in card
        assert "promote: done" in card, "the steps it ran, in order"
        assert "abc1234def56" in card and "This card is its onboarding record." in card
        assert "Abandon" not in card and "Verify" not in re.sub(r"<[^>]+>", "", card).split(
            "What happened")[0], "nothing offered: it was for then"
        assert onboard.read_runs(page_lab["repo"]) == kept, "opening a card writes nothing"

    def test_one_that_stopped_is_never_green_and_names_where(self, page_lab):  # noqa: F811
        from modules.nsot import onboard
        row = self._verified(page_lab, "192.0.2.13", ok=False, upto=2)
        kept = onboard.read_runs(page_lab["repo"])
        card = _card(page_lab, card_href(self._row(page_lab)[0]))
        assert onboard.read_runs(page_lab["repo"]) == kept, "opening the card writes nothing"
        assert 'class="op-card op-warn"' in card and "Stopped at rotate" in card
        stopped = next(s["step"] for s in row["steps"] if not s["ok"])
        drawn = re.search(r"Stopped at (\w+)", card).group(1)
        assert drawn == stopped and row["reason"] in card, (
            "the card names where the recorded run stopped, and why, as the record holds it")
        assert "persist: did not run" in card

    def test_an_abandon_s_and_an_adopt_s_rows_and_another_device_s_run_open_none(
            self, page_lab):  # noqa: F811
        from modules.nsot import onboard
        others = [onboard.record_run(page_lab["repo"], kind, "Lab", "r3", "alex@example.com",
                                     {"ok": True, "steps": [], "released": "r3"})["row"]
                  for kind in ("abandon", "adopt")]
        assert all(card_href(r) is None for r in self._row(page_lab))
        assert all(onboard.find_run(page_lab["repo"], "r3", onboard.run_id(r)) is None
                   for r in others), "only a Verify has a card to open"
        row = self._verified(page_lab, "192.0.2.13")
        assert onboard.find_run(page_lab["repo"], "r3", onboard.run_id(row)) == row
        assert onboard.find_run(page_lab["repo"], "s9", onboard.run_id(row)) is None
        assert onboard.find_run(page_lab["repo"], "r3", "onboard-" + "0" * 16) is None

    def test_an_unreadable_record_draws_the_page_as_usual(self, page_lab, monkeypatch):  # noqa: F811
        from modules.nsot import onboard
        href = card_href(self._row(page_lab)[0]) if self._row(page_lab) else None
        assert href is None
        self._verified(page_lab, "192.0.2.13")
        href = card_href(self._row(page_lab)[0])
        monkeypatch.setattr(onboard, "read_runs", lambda repo: {
            "state": "unreadable", "rows": [], "error": "planted"})
        assert _card(page_lab, href) == ""
        with pytest.raises(OSError, match="planted"):
            onboard.find_run(page_lab["repo"], "r3", href.split("result=")[1].split("&")[0])

    def test_its_row_s_record_names_each_step_in_words(self, page_lab):  # noqa: F811
        """C4599: the row's Steps and Remaining drew each step's recorded dict."""
        from modules.nsot import onboard
        row = self._verified(page_lab, "192.0.2.13", ok=False, upto=2)
        kept = onboard.read_runs(page_lab["repo"])
        text = re.sub(r"<[^>]+>", " ", self._row(page_lab)[0])
        assert onboard.read_runs(page_lab["repo"]) == kept, "drawing the row writes nothing"
        assert "{'step'" not in text and "{&#39;step" not in self._row(page_lab)[0]
        assert "verify ok; capture ok; rotate FAILED; remove rw did not run" in text
        drawn = re.search(r"verify ok;[^.]*?did not run", text).group(0).split("; ")
        assert [d.rsplit(" ", 3 if d.endswith("did not run") else 1)[0].replace(" ", "_")
                for d in drawn] == [s["step"] for s in row["steps"]][:len(drawn)], (
            "every recorded step is named, in words, in the record's order")

    def test_a_device_not_in_the_inventory_has_no_card_to_open(self, page_lab):  # noqa: F811
        """A device still pending (or abandoned) has no page of its own to draw the card on:
        its Verify's row opens none, read through the reader both History pages call."""
        from modules import history_sources as HS
        from modules.nsot import onboard
        from modules.nsot.listref import resolve
        self._verified(page_lab, "192.0.2.13")
        onboard.record_run(page_lab["repo"], "verify", "Lab", "edge9", "alex@example.com",
                           {"ok": False, "steps": [], "reason": "did not answer"})
        got = HS.timeline(resolve("Lab"), kinds=["onboarding"])
        cards = {tuple(e["devices"]): e.get("card") for e in got["events"]
                 if e["kind"] == "onboarding"}
        assert cards[("r3",)] and cards[("edge9",)] is None, cards
