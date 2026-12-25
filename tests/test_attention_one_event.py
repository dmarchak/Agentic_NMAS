"""One change, one row on Needs attention (C2806; the operator, H11 W1, 2026-11-08: "link them
as one event"). In every H11 walk one change on a device drew two Critical rows: self-healing's
(a proposal, a can't-fix or a hold, the item with the person's action on it) and the drift
check's "<device> has drifted from its golden", each looking like the whole story.

- **The drift row folds into the heal row** of the same device and network: drawn "Also: …"
  in it, its id kept for the record, the heal row's action unchanged.
- **Which heal row leads** when a device has two: a proposal, then a can't-fix, then a hold.
- **What does not fold:** another device's drift, the same device on another network, a hold
  naming several devices (a fleet hold), and a dry-run record, which still attaches to the
  drift row (C2817), the drift row staying the item to act on.
- **What follows the drift row:** a row attached to it (a queued drift item) moves with it to
  the heal row, never giving its action.
- **The count** is the page's: one row.
"""
import time

from modules import attention as A
from tests.test_needs_attention import _panel

NOW = time.time()
NET = "Default"


def _drift(host="r3", lst=NET):
    return A.row(source="drift", kind="drifted", key=f"{lst}:drifted:{host}", level="danger",
                 what=f"{host} has drifted from its golden", cause="differs by 2 lines",
                 action={"label": "Capture it, or put it back", "open": "drift",
                         "device": host, "list": lst},
                 devices=[host], since=NOW - 300, operands={"list": lst})


def _heal(kind, host="r3", lst=NET, key="hd-0000000000a1", devices=None):
    level = "warning" if kind == "held" else "danger"
    return A.row(source="heal", kind=kind, key=key, level=level,
                 what=f"{host}: a line was added. Mercury has a fix: it needs your decision",
                 cause="a fix that needs a person",
                 action={"label": f"Review the fix for {host}", "open": "heal_proposal",
                         "list": lst, "decision": key, "device": host},
                 devices=devices or [host], since=NOW - 290, event=key,
                 operands={"list": lst, "decision": key})


def _queued(host="r3", lst=NET):
    # The approvals source's own shape for a queued drift item (`approvals_source`).
    return A.row(source="approvals", kind="pending", key=f"q-{host}", level="warning",
                 what="An approval is waiting: capture the golden",
                 cause="queued by the drift check; nothing is done until a person approves it",
                 action={"label": f"Capture {host}'s golden from its History tab, which "
                                  "closes this; or let it expire",
                         "href": f"/v2/device/{host}?tab=history"},
                 devices=[host], operands={"kind": "capture", "list": lst},
                 attach_to=f"drift:{lst}:drifted:{host}")


def _page(monkeypatch, *rows):
    src = lambda: A.source_result("drift", "Drift", read_at=NOW, took_ms=1,  # noqa: E731
                                  rows=list(rows), checked="read")
    monkeypatch.setattr(A, "SOURCES", (src,))
    return A.needs_attention()


class TestOneChangeOneRow:
    def test_a_proposal_takes_its_device_s_drift_row(self, monkeypatch):
        page = _page(monkeypatch, _drift(), _heal("proposal"))
        (r,) = page["rows"]
        assert (r["source"], r["kind"]) == ("heal", "proposal")
        assert r["action"]["open"] == "heal_proposal", "the heal row keeps its own action"
        assert [(x["id"], x["what"]) for x in r["attached"]] == [
            (f"drift:{NET}:drifted:r3", "r3 has drifted from its golden")]
        assert "Also: r3 has drifted from its golden" in _panel(page)

    def test_a_cant_fix_and_a_hold_each_take_it(self, monkeypatch):
        for kind in ("cant_fix", "held"):
            (r,) = _page(monkeypatch, _drift(), _heal(kind))["rows"]
            assert (r["kind"], [x["source"] for x in r["attached"]]) == (kind, ["drift"])

    def test_a_proposal_leads_a_cant_fix_and_a_hold(self, monkeypatch):
        # The proposal in the middle, so neither the first nor the last row seen leads by place.
        page = _page(monkeypatch, _heal("held", key="hd-h"), _drift(),
                     _heal("proposal", key="hd-p"), _heal("cant_fix", key="hi-c"))
        lead = next(r for r in page["rows"] if r["attached"])
        assert (lead["kind"], len(page["rows"])) == ("proposal", 3)

    def test_the_count_is_the_page_s(self, monkeypatch):
        page = _page(monkeypatch, _drift(), _heal("proposal"))
        assert page["headline"] == "1 thing(s) need attention"


class TestWhatDoesNotFold:
    def test_another_device_s_drift_stays_its_own_row(self, monkeypatch):
        page = _page(monkeypatch, _drift("r4"), _heal("proposal", host="r3"))
        assert len(page["rows"]) == 2 and not any(r["attached"] for r in page["rows"])

    def test_the_same_name_on_another_network_stays_its_own_row(self, monkeypatch):
        page = _page(monkeypatch, _drift(lst="lab9"), _heal("proposal", lst=NET))
        assert len(page["rows"]) == 2

    def test_a_fleet_hold_folds_no_device_s_drift(self, monkeypatch):
        page = _page(monkeypatch, _drift("r3"),
                     _heal("held", host="r3", devices=["r3", "r4", "r6"]))
        assert len(page["rows"]) == 2

    def test_a_dry_run_record_still_attaches_to_the_drift_row(self, monkeypatch):
        mark = _heal("proposal", key="hd-dry")
        mark["kind"] = "would_heal"
        mark["attach_to"] = f"drift:{NET}:drifted:r3"
        (r,) = _page(monkeypatch, _drift(), mark)["rows"]
        assert (r["source"], [x["id"] for x in r["attached"]]) == ("drift", [mark["id"]])


class TestWhatFollows:
    def test_a_row_attached_to_the_drift_row_moves_with_it_never_giving_its_action(
            self, monkeypatch):
        (r,) = _page(monkeypatch, _drift(), _queued(), _heal("proposal"))["rows"]
        assert r["kind"] == "proposal" and r["action"]["open"] == "heal_proposal"
        assert sorted(x["source"] for x in r["attached"]) == ["approvals", "drift"]


class TestAnAttachedDeviceFoldsItsSymptoms:
    """C2806, the rest (H11 W2: r8's one change raised s5's "is not answering" and "could not be
    checked for drift" as rows of their own while self-healing held s5 in r8's incident): a
    device self-healing attached to an open incident folds its symptoms under that incident's
    row, as the incident's own device's rows fold (C3843). Its own drift is a change of its own
    and stays its row; a device with an open incident of its own folds under that one."""

    IID = "hi-0000000000a1"

    def parent(self, iid=None, host="r8"):
        top = _heal("cant_fix", host=host, key=f"hd-{host}00000000a1")
        top["incident_page"] = {"id": iid or self.IID, "list": NET}
        return top

    def listed(self, attached=("s5",), more=()):
        rows = [{"id": self.IID, "device": "r8", "resolved": False, "since": NOW - 400,
                 "attached": list(attached)}]
        return {"unreadable": [], "rows": rows + list(more)}

    @staticmethod
    def not_answering(host="s5"):
        return A.row(source="reachability", kind="not-answering", key="not-answering",
                     level="danger", what=f"{host} is not reachable", cause="3 misses",
                     action={"label": "Check its path"}, devices=[host], since=NOW - 200)

    @staticmethod
    def unchecked(host="s5"):
        return A.row(source="drift", kind="unreachable", key=f"{NET}:unreachable:{host}",
                     level="warning", what=f"{host} could not be checked for drift",
                     cause="no answer", action={"label": "Check the device answers"},
                     devices=[host], since=NOW - 200)

    @staticmethod
    def alert(host="s5", since=NOW - 200):
        return A.row(source="grafana", kind="incident", key=f"grafana:{host}", level="danger",
                     what=f"Device unreachable (SNMP) is alerting on {host}", cause="firing",
                     action={"label": "Read the rule"}, devices=[host], since=since,
                     operands={"members": [{"rule": "Device unreachable (SNMP)",
                                            "device": host, "interface": ""}]})

    def fold(self, rows, listed=None):
        return A._fold_device_rows_into_incidents(rows, lst=NET, listed=listed or self.listed())

    def test_its_unreachability_its_unread_drift_and_its_alert_fold_under_the_incident(self):
        top = self.parent()
        got = self.fold([top, self.not_answering(), self.unchecked(), self.alert()])
        assert got == [top], [r["what"] for r in got]
        assert top["folded_evidence"] == 3
        assert {r["evidence_of"] for r in top["folded"]} == {self.IID}
        assert [r["level"] for r in top["folded"]] == ["danger", "warning", "danger"]

    def test_its_own_drift_is_its_own_change_and_stays(self):
        drifted = _drift("s5")
        got = self.fold([self.parent(), drifted])
        assert drifted in got and "evidence_of" not in drifted

    def test_a_device_not_attached_keeps_its_rows(self):
        row = self.not_answering("s4")
        got = self.fold([self.parent(), row])
        assert row in got and "evidence_of" not in row

    def test_a_row_about_several_devices_stays_whole(self):
        row = self.not_answering()
        row["devices"] = ["s5", "s4"]
        got = self.fold([self.parent(), row])
        assert row in got and "evidence_of" not in row

    def test_an_alert_older_than_the_incident_stays_its_own_row(self):
        old = self.alert(since=NOW - 400 - A.DEVICE_ALERT_SLACK_S - 60)
        got = self.fold([self.parent(), old])
        assert old in got and "evidence_of" not in old

    def test_a_device_with_its_own_open_incident_folds_under_that_one(self):
        own = {"id": "hi-0000000000b2", "device": "s5", "resolved": False, "since": NOW - 250,
               "attached": []}
        theirs, mine = self.parent(), self.parent(iid="hi-0000000000b2", host="s5")
        row = self.alert()
        got = self.fold([theirs, mine, row], listed=self.listed(more=[own]))
        assert row not in got and row["evidence_of"] == "hi-0000000000b2"
        assert "folded" not in theirs

    def test_the_incident_list_names_the_attached_devices(self):
        """The list row's ``attached`` (`incidents_list.attached_devices`): each attached
        member's device once, sorted, the incident's own device never among them."""
        from modules import incidents_list

        inc = {"device": "r8", "attached": [{"device": "s5"}, {"device": "s2"},
                                            {"device": "s5"}, {"device": "r8"}, {}]}
        assert incidents_list.attached_devices(inc, "r8") == ["s2", "s5"]
        assert incidents_list.attached_devices(None, "r8") == []


class TestADryRunsMarkIsItsIncidentsAction:
    """C4665: a dry-run would-heal's Right / Wrong rides on its device's drift row (C2817), and
    that drift row folds under the record's incident's own row (C3843), which offered only Open
    <device>: so the incident page, whose one action is its row's, never asked "Was that the
    right fix?". The incident's row takes the mark as its action, and the mark moves (its form
    drawn once)."""

    IID = "hi-0000000000c1"
    DID = "hd-0000000000c1"

    def would_heal(self, host="edge-b", incident=None):
        # `heal_source`'s would-heal row, as it is built (its action, its mark, its attach).
        r = A.row(source="heal", kind="would_heal", key=self.DID, level="warning",
                  what=f"Self-healing: dry run on {NET}: it would have healed {host}",
                  cause="Unanswered", action={"label": A.MARK_WORDS, "open": "heal_mark",
                                              "list": NET, "decision": self.DID, "device": host},
                  devices=[host], since=NOW - 280,
                  operands={"list": NET, "decision": self.DID, "incident": self.IID},
                  attach_to=f"drift:{NET}:drifted:{host}")
        r["attach_action"] = False
        r["heal_mark"] = {"list": NET, "decision": self.DID, "mark": None, "unreadable": "",
                          "incident": incident or self.IID}
        return r

    def listed(self, host="edge-b"):
        return {"unreadable": [], "rows": [{
            "id": self.IID, "device": host, "resolved": False, "state": "needs_person",
            "since": NOW - 300, "title": f"{host} drifted", "attached": [],
            "href": f"/v2/incidents/{self.IID}?list={NET}"}]}

    def needs_attention(self, *rows, listed=None):
        listed = listed or self.listed()
        rows = A._attach([*rows])
        rows = A._incidents_agree(rows, lst=NET, listed=listed)
        return A._fold_device_rows_into_incidents(rows, lst=NET, listed=listed)

    def test_the_incident_s_row_asks_the_mark_and_the_page_draws_it(self):
        from modules import incident_page as IP

        got = self.needs_attention(_drift("edge-b"), self.would_heal())
        assert len(got) == 1, [r["what"] for r in got]
        top = got[0]
        assert top["incident_page"]["id"] == self.IID
        assert A.first_action(top) == "heal_mark", top["action"]
        assert top["action"]["decision"] == self.DID and top["action"]["label"] == A.MARK_WORDS
        assert top["heal_mark"]["decision"] == self.DID
        drift = top["folded"][0]
        assert drift["kind"] == "drifted" and not drift.get("heal_marks"), "the mark moved"
        item = IP.item_of({"rows": got, "store": {"state": "ok"}}, self.IID,
                          [{"id": self.DID}], NET, "edge-b")
        assert item["first"] == "heal_mark" and item["row"]["heal_mark"]["decision"] == self.DID

    def test_another_incident_s_mark_stays_on_its_drift_row(self):
        got = self.needs_attention(_drift("edge-b"), self.would_heal(incident="hi-0000000000ff"))
        top = got[0]
        assert A.first_action(top) == "device", top["action"]
        assert [m["decision"] for m in top["folded"][0]["heal_marks"]] == [self.DID]

    def test_a_row_with_a_control_of_its_own_keeps_it(self):
        top = _heal("proposal", host="edge-b", key="hd-0000000000d1")
        top["incident_page"] = {"id": self.IID, "list": NET}
        got = self.needs_attention(top, _drift("edge-b"), self.would_heal())
        lead = next(r for r in got if r is top)
        assert A.first_action(lead) == "heal_proposal"


def test_c2250_a_silent_device_is_one_row_on_the_page(monkeypatch):
    """C2250 (PHASE8_PLAN 20.5): through the whole pipeline and the panel, a device that does
    not answer, whose drift check could not read it either, is one row, its unread drift under
    it said as the same silence; another device's drift row stays its own."""
    down = A.row(source="reachability", kind="not-answering", key="not-answering",
                 level="danger", what="s5 is not reachable", cause="3 misses",
                 action={"label": "Check its path"}, devices=["s5"], since=NOW - 200)
    unread = A.row(source="drift", kind="unreachable", key=f"{NET}:unreachable:s5",
                   level="warning", what="s5 could not be checked for drift", cause="no answer",
                   action={"label": "Check the device answers"}, devices=["s5"],
                   since=NOW - 150)
    page = _page(monkeypatch, down, unread, _drift("r3"))
    tops = {r["what"] for r in page["rows"]}
    assert tops == {"s5 is not reachable", "r3 has drifted from its golden"}, tops
    (lead,) = [r for r in page["rows"] if r["kind"] == "not-answering"]
    assert [r["what"] for r in lead["folded"]] == ["s5 could not be checked for drift"]
    html = _panel(page)
    assert "1 more item saying the same silence" in html
    assert "s5 could not be checked for drift" in html
