"""An acknowledgement can be withdrawn (C2971; the operator, 2026-11-10: "don't acknowledge r7's
rows. They're not stale", after rows had been acknowledged and nothing could take that back).

A person withdraws ONE acknowledgement, named by its row, its event and when it was made, with
a reason of the acknowledgement's own shape. The record stays append-only: the withdrawal is a
new line naming the acknowledgement, both are kept, and History draws both. Every other reader
takes the acknowledgements in force (`acknowledgements.read`), so the row comes back on Needs
attention while its event stands.

On s3's REAL reboot (the restarts tests' capture) acknowledged through the real route, and on
History's shared-record fixture (tests/test_history_by_network.py):

- the store: a withdrawal leaves the acknowledgement in the record and out of what is read in
  force; one already withdrawn, one not recorded, a reason without the shape of one, no person
  and an unreadable record are refused, each naming what it compared, nothing appended;
- the route: Withdraw posts as the verified person, answers in place, invalidates the
  acknowledgements, and the restart's row is back on Needs attention; a second press is
  refused (409) with the reason typed kept;
- History: an acknowledgement in force carries its Withdraw control; once withdrawn it is
  marked so with who and why, the withdrawal is its own row, and the control is gone.
"""

import json
import re
import time

import pytest

from tests.test_acknowledge import _ack, _attention, _client, _only, _restarts_cached, store  # noqa: F401
from tests.test_history_by_network import _timeline_of, shared  # noqa: F401
from tests.test_restarts import _read
from tests.test_settings_v2 import networks  # noqa: F401

WHY = "the drops are real: the collector streams are half-open again"


def _acked(monkeypatch):
    """s3's restart row acknowledged through the real route; ``(row, the acknowledgement)``."""
    from modules import acknowledgements as ACK

    _restarts_cached(monkeypatch, _read(now=time.time()))
    _only(monkeypatch, "restart_source")
    row = _attention()["rows"][0]
    assert _ack(row["id"], row["event"], "expected during the backup window").status_code == 200
    return row, ACK.read()["rows"][0]


def _lines(store_dir):
    path = store_dir / "acknowledgements.jsonl"
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


class TestTheStore:
    def test_a_withdrawal_keeps_both_and_reads_the_acknowledgement_as_gone(self, store,
                                                                           monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        got = ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY,
                           by="b@example.invalid", verified="access")
        assert got["kind"] == ACK.WITHDRAWAL and got["by"] == "b@example.invalid"
        assert got["withdraws"] == {"row": ack["row"], "event": ack["event"], "at": ack["at"]}
        assert got["why"] == WHY and got["verified"] == "access" and got["at"]
        assert ACK.read()["rows"] == [], "read in force: the acknowledgement is gone"
        every = ACK.read(every=True)["rows"]
        assert [r.get("kind") == ACK.WITHDRAWAL for r in every] == [False, True], \
            "both lines are kept, the acknowledgement first"
        assert ACK.key(every[0]) == ACK.key(ack)
        assert len(_lines(store)) == 2, "append-only: nothing rewritten"

    def test_a_second_withdrawal_is_refused_naming_who_withdrew_it(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY, by="b@example.invalid",
                     verified="access")
        with pytest.raises(ACK.Refused, match=r"withdrawn already, by b@example\.invalid at "):
            ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY, by="c@example.invalid",
                         verified="access")
        assert len(_lines(store)) == 2, "the refusal appended nothing"

    def test_an_acknowledgement_not_recorded_is_refused_naming_both(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        with pytest.raises(ACK.Refused, match=r"no acknowledgement of .* made at "
                                              r"'2026-01-01T00:00:00Z' is recorded"):
            ACK.withdraw(ack["row"], ack["event"], "2026-01-01T00:00:00Z", why=WHY,
                         by="b@example.invalid", verified="access")
        assert len(_lines(store)) == 1

    @pytest.mark.parametrize("why", ["", "ok", "wrong ok"])
    def test_a_reason_without_the_shape_of_one_is_refused(self, store, monkeypatch, why):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        with pytest.raises(ACK.Refused, match="a withdrawal needs a reason"):
            ACK.withdraw(ack["row"], ack["event"], ack["at"], why=why, by="b@example.invalid",
                         verified="access")
        assert len(_lines(store)) == 1

    def test_no_person_is_refused(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        with pytest.raises(ACK.Refused, match="names the person"):
            ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY, by="", verified="")
        assert len(_lines(store)) == 1

    def test_an_unreadable_record_is_refused_and_nothing_added(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        path = store / "acknowledgements.jsonl"
        path.write_text(path.read_text() + "{torn\n")
        with pytest.raises(ACK.Refused, match="could not be read, so nothing was added"):
            ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY, by="b@example.invalid",
                         verified="access")
        assert path.read_text().endswith("{torn\n")

    def test_withdrawing_one_leaves_another_acknowledgement_of_the_row_in_force(self):
        """A withdrawal names ONE acknowledgement by row, event and time: another of the same
        row (a later event's) stays in force."""
        from modules import acknowledgements as ACK

        a = {"row": "restarts:Lab|s3|e1", "event": "e1", "at": "2026-12-01T00:00:00Z"}
        b = {"row": "restarts:Lab|s3|e1", "event": "e2", "at": "2026-12-02T00:00:00Z"}
        w = {"kind": ACK.WITHDRAWAL, "row": a["row"], "event": "e1",
             "withdraws": {"row": a["row"], "event": "e1", "at": a["at"]}}
        assert ACK.in_force([a, b, w]) == [b]
        assert ACK.in_force([a, b]) == [a, b], "the control: nothing withdrawn, both in force"


class TestTheRoute:
    def _post(self, w, why):
        return _client().post("/v2/attention/withdraw",
                              data={"row": w["row"], "event": w["event"], "at": w["at"],
                                    "why": why})

    def test_withdrawn_as_the_verified_person_the_row_comes_back(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        row, ack = _acked(monkeypatch)
        assert _attention()["rows"] == [], "acknowledged: the row left"
        got = self._post(ACK.handle(ack), WHY)
        assert got.status_code == 200, got.get_data(as_text=True)
        html = got.get_data(as_text=True)
        assert "Withdrawn by you" in html and f'id="{ACK.handle(ack)["id"]}"' in html
        assert "acknowledgements" in got.headers.get("X-NMAS-Invalidates", "")
        rec = ACK.read(every=True)["rows"][-1]
        assert rec["kind"] == ACK.WITHDRAWAL and rec["by"] == "test-person@example.invalid"
        assert rec["verified"] == "access" and rec["why"] == WHY
        assert [r["id"] for r in _attention()["rows"]] == [row["id"]], \
            "its event stands, so its row is back"

    def test_a_second_press_is_refused_in_place_with_the_reason_kept(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        w = ACK.handle(ack)
        assert self._post(w, WHY).status_code == 200
        again = self._post(w, "pressed twice by mistake in another tab")
        assert again.status_code == 409
        html = re.sub(r"\s+", " ", again.get_data(as_text=True))
        assert "Not withdrawn:" in html and "withdrawn already, by test-person@example.invalid" \
            in html
        assert 'value="pressed twice by mistake in another tab"' in html, "the reason is kept"
        assert len(_lines(store)) == 2

    def test_a_short_reason_is_refused_and_the_row_stays_acknowledged(self, store, monkeypatch):
        from modules import acknowledgements as ACK

        _row, ack = _acked(monkeypatch)
        got = self._post(ACK.handle(ack), "wrong")
        assert got.status_code == 409 and "a withdrawal needs a reason" in got.get_data(
            as_text=True)
        assert _attention()["rows"] == []


class TestHistory:
    def test_in_force_it_carries_its_withdraw_and_withdrawn_it_says_so(self, shared):
        from modules import acknowledgements as ACK

        before = _timeline_of(shared, "Default")
        assert "Acknowledged: r1&#39;s rotation row" in before
        assert 'hx-post="/v2/attention/withdraw' in before and "Withdraw…" in before
        ack = ACK.read()["rows"][0]
        w = ACK.handle(ack)
        # The control as drawn names the acknowledgement the record holds: its operands.
        for name in ("row", "event", "at"):
            assert f'name="{name}" value="{w[name]}"' in before, name
        pressed = shared["client"].post("/v2/attention/withdraw",
                                        data={"row": w["row"], "event": w["event"],
                                              "at": w["at"], "why": WHY})
        assert pressed.status_code == 200, pressed.get_data(as_text=True)
        assert ACK.read()["rows"] == [], "the press withdrew the acknowledgement drawn"
        after = _timeline_of(shared, "Default")
        assert "Acknowledgement withdrawn: r1&#39;s rotation row" in after
        assert "Acknowledged: r1&#39;s rotation row" in after, "the acknowledgement stays"
        # The acknowledgement's own row: marked withdrawn, its record naming who and why.
        ack_row = after.split("Acknowledged: r1&#39;s rotation row", 1)[1].split("</details>")[0]
        assert re.search(r'class="tl-mark"> · withdrawn<', after), "the mark on its line"
        assert "<dt>Withdrawn</dt>" in after and WHY in after
        assert "Withdraw…" not in ack_row
        assert 'hx-post="/v2/attention/withdraw' not in after, \
            "nothing left in force to withdraw"

    def test_a_restart_acknowledged_carries_its_withdraw_and_withdrawn_is_unacknowledged(
            self, store, monkeypatch):
        from modules import acknowledgements as ACK
        from modules import device_page
        from modules.nsot import listref

        _row, ack = _acked(monkeypatch)
        monkeypatch.setattr("modules.nsot.repo.golden_history", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.hostvars.intent_commits", lambda *a, **k: [])
        monkeypatch.setattr("modules.nsot.receipts.read",
                            lambda *a, **k: {"state": "absent", "rows": []})
        ref = listref.ListRef(name="Lab", slug="lab", data_dir=str(store), repo_dir=str(store),
                              csv_path="")

        def restart():
            return [e for e in device_page.history(ref, {"hostname": "s3"})["events"]
                    if e["kind"] == "restart"][0]
        ev = restart()
        assert ev["acknowledged"]["withdraw"] == ACK.handle(ack)
        ACK.withdraw(ack["row"], ack["event"], ack["at"], why=WHY, by="b@example.invalid",
                     verified="access")
        ev = restart()
        assert ev["acknowledged"] is None and "acknowledged" not in ev["marks"]
        assert ev["outcome"] == "crash"


class TestAKnownNoiseClassification:
    """C4570 (3), the board's answer 2: a classification (`modules/known_noise.py`, an
    acknowledgement of its own kind) is removed with who removed it by History's Withdraw…,
    the one withdrawal every acknowledgement has (C2971), never a second."""

    def test_history_draws_it_with_its_withdraw_and_the_press_removes_it_naming_who(
            self, shared):
        from modules import acknowledgements as ACK
        from modules import known_noise as KN

        KN.record("Default", "r2", "vios_l2", "%LINK-2-INTVULN", ["GigabitEthernet0/2"],
                  why="a vIOS emulation message, the switch forwards normally",
                  by="a@example.invalid", verified="access")
        held = KN.in_force("Default")["records"]
        assert list(held) == [("vios_l2", "LINK-2-INTVULN")]
        w = ACK.handle(held[("vios_l2", "LINK-2-INTVULN")])
        title = "Acknowledged: %LINK-2-INTVULN on vios_l2 classified as known noise on Default"
        before = _timeline_of(shared, "Default")
        assert title in before
        row = before.split(title, 1)[1].split("</details>")[0]
        assert "Withdraw…" in row
        for name in ("row", "event", "at"):
            assert f'name="{name}" value="{w[name]}"' in row, name
        pressed = shared["client"].post("/v2/attention/withdraw",
                                        data={"row": w["row"], "event": w["event"],
                                              "at": w["at"], "why": WHY})
        assert pressed.status_code == 200, pressed.get_data(as_text=True)
        assert KN.in_force("Default")["records"] == {}, "withdrawn, it is in force no more"
        rec = ACK.read(every=True)["rows"][-1]
        assert (rec["kind"], rec["by"], rec["why"]) == (
            ACK.WITHDRAWAL, "test-person@example.invalid", WHY)
        after = _timeline_of(shared, "Default")
        assert ("Acknowledgement withdrawn: %LINK-2-INTVULN on vios_l2 classified as known "
                "noise on Default") in after
