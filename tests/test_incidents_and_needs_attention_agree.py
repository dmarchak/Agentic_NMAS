"""Needs attention and Troubleshooting › Incidents agree, from tonight's real stores (C3699,
C3700, C3701; the operator, 2026-11-14: "Fix so both pages derive from one source: an open
incident that needs a person ⇔ a Needs attention row linking to it (acknowledged ones shown as
acknowledged on both). Add a test of that invariant in both directions, from tonight's real
stores").

**The stores:** tests/fixtures/incidents_agree/default-2026-11-14T1725Z.json, Default's heal
incidents, step log and decisions and the alerts reader's firing instances as the NMAS host held
them at 2026-11-14 17:25 UTC, read by Mercury's own reads (the capture script keeps ids, states,
times, keys and Mercury's words; every configuration line left out, masked by `redact_text`, a
person's address and each lab address replaced). Two disagreements were in them:
- r7's two lost streams (101, 102) fired on Needs attention with no open incident: their
  incident `hi-126fa0771352` was closed at can't fix four seconds after it opened (the rule
  before C2813), and the alert, once an episode, never sighted it again (C3699);
- r6's `hi-22823de626cc` read "needs a person" on Incidents for six days, its record closed
  "withdrawn: r6 read back at its golden" (C3700), with no Needs attention row.

**The invariant, both directions** (`agreement`): every open incident the Incidents list says
needs a person is linked by a Needs attention row (one row of its own if no other names it),
and every row linking an incident links one that is open and needs a person. Needs attention's
rows here are the two sources that link incidents, as Mercury composes them: self-healing's
(`heal_source` over the captured decisions and step log) and the lost stream's row as Grafana's
source drew it tonight (its action and devices as read from the host), with the two linking
steps and `_incidents_agree`. **What it cannot see, stated:** the rest of Needs attention's
sources link no incident (they are not read here), and an acknowledgement of a Grafana row is
keyed on the alert, not the incident.
"""
import json
import os

import pytest

from tests.test_heal_policy import confirm
from tests.test_sdn_connections import networks  # noqa: F401  (a fixture)

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "incidents_agree",
                       "default-2026-11-14T1725Z.json")
NET = "Default"
#: The lost streams' row as Grafana's source drew it on the host at 17:20 UTC (its id, action
#: and devices, from Needs attention's own answer; tonight's only firing alerts).
STREAM_ROW = {"id": "grafana:incident:nmas-tel-r7-101:2026-11-08T21:30:50Z", "source": "grafana",
              "kind": "incident", "level": "warning", "devices": ["r7"],
              "networks": {"r7": [NET]},
              "what": "r7: 2 telemetry streams lost (101, 102)",
              "action": {"device": "r7", "open": "resubscribe", "subs": ["101", "102"],
                         "label": "Re-subscribe r7's telemetry (101, 102)"}}
OLD_R7, R6, R4 = "hi-126fa0771352", "hi-22823de626cc", "hi-431eaa1fa107"


def load() -> dict:
    with open(FIXTURE, encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def stores(networks, monkeypatch):  # noqa: F811
    """Default with self-healing in dry run, tonight's stores in place: the incidents in their
    own store's file (the triggers write it), the step log and decisions through their reads."""
    from modules import attention as A
    from modules import neighbours as N
    from modules.heal import decisions as HD
    from modules.heal import incidents, steplog
    from modules.heal import triggers as T
    from modules.nsot import blast_radius as BR

    fx = load()
    confirm(NET, heal_mode="dry_run")
    devices = sorted({i["device"] for i in fx["incidents"] if i.get("device")})
    monkeypatch.setattr(A, "_device_networks", lambda: {d: [NET] for d in devices})
    monkeypatch.setattr(A, "_inventory", lambda: ((set(devices), {}), ""))
    monkeypatch.setattr(N, "committed_intents", lambda repo: ({}, ""))
    monkeypatch.setattr(BR, "host_networks", lambda: [])
    os.makedirs(os.path.dirname(incidents.path(NET)), exist_ok=True)
    with open(incidents.path(NET), "w", encoding="utf-8") as fh:
        json.dump({"version": incidents.VERSION, "incidents": fx["incidents"]}, fh)
    monkeypatch.setattr(steplog, "incidents", lambda net, **kw: {
        "state": "ok", "error": "", "entries": fx["steplog"] if net == NET else []})
    monkeypatch.setattr(HD, "decisions", lambda net, **kw: fx["decisions"] if net == NET else [])
    # The alerts' episodes as the host's cursor held them: both seen when they began.
    from modules.evidence_pack import alert_key, firing
    seen = sorted(alert_key(i) for i in firing(fx["alerts"]))
    T._move(lambda d: d.setdefault("seen", {}).__setitem__("grafana-alerts", seen))
    return fx


def listed() -> dict:
    from modules import incidents_list
    return incidents_list.rows(NET)


def attention_rows(fx) -> list:
    """Needs attention's rows that link incidents, composed as `needs_attention` composes them
    (the heal source's own links, the stream rows' links, then `_incidents_agree`)."""
    from modules import attention as A

    got = A.heal_source(got=fx["decisions"])
    rows = [dict(r) for r in got["rows"]] + [json.loads(json.dumps(STREAM_ROW))]
    for r in rows:
        r.setdefault("networks", {d: [NET] for d in r.get("devices") or []})
    A._link_stream_incidents(rows)
    return A._incidents_agree(rows, NET)


def agreement(fx) -> dict:
    """Both directions: open incidents needing a person with no row linking them, and rows
    linking an incident that is not open needing a person."""
    rows = listed()["rows"]
    needs = {r["id"] for r in rows if not r["resolved"] and r["state"] == "needs_person"}
    links = {}
    for top in attention_rows(fx):
        for r in [top] + list(top.get("folded") or []):
            iid = (r.get("incident_page") or {}).get("id")
            if iid:
                links.setdefault(iid, []).append(r["id"])
    return {"needs": needs, "links": links,
            "unlinked": sorted(needs - set(links)),
            "wrong_links": sorted(set(links) - needs)}


class TestTonightsDisagreements:
    def test_r7s_firing_episode_held_only_by_a_closed_incident(self, stores):
        """The measured cause: the alerts' keys are the closed incident's, and no open
        incident holds them."""
        from modules.evidence_pack import alert_key, firing
        from modules.heal import incidents

        old = next(i for i in stores["incidents"] if i["id"] == OLD_R7)
        keys = {f"alert:{alert_key(i)}" for i in firing(stores["alerts"])}
        assert old["state"] == "closed" and old["closed_why"].startswith("cant_fix:")
        assert keys and keys <= incidents._keys(old)
        assert not [i for i in incidents.read(NET)["incidents"]
                    if i.get("state") in incidents.OPEN_STATES and i["device"] == "r7"]

    def test_the_episode_is_sighted_again_into_an_open_incident_once(self, stores):
        from modules.heal import incidents
        from modules.heal import triggers as T

        got = T.from_alerts("grafana-alerts", stores["alerts"])
        assert got["sighted"] == 2, got
        (back,) = [i for i in incidents.read(NET)["incidents"]
                   if i.get("state") in incidents.OPEN_STATES and i["device"] == "r7"]
        # C3702: the incident it held reopens, its id kept and its close kept on it.
        assert back["id"] == OLD_R7 and back["state"] == "watching", back["state"]
        assert "closed_at" not in back and "closed_why" not in back
        (gone,) = back["resighted"]
        assert gone["closed_why"].startswith("cant_fix:") and back["resighted_seen"] == 1
        from modules.evidence_pack import alert_key, firing
        keys = {f"alert:{alert_key(i)}" for i in firing(stores["alerts"])}
        assert len(keys) == 2 and keys <= incidents._keys(back), "both streams' alerts held"
        assert back["triggers"][-1]["subscription"] in ("101", "102")
        assert OLD_R7 in back["triggers"][-1]["words"], "it says why it reopened"
        # Held now by an open incident: the next reads sight nothing.
        assert T.from_alerts("grafana-alerts", stores["alerts"])["sighted"] == 0

    def test_an_episode_that_fires_on_reopens_its_one_incident_after_every_close(self, stores):
        """C3702 (the operator, 2026-11-14: "while an alert episode fires, exactly one incident
        is open for it ... fold repeats into one recurring record instead of stopping"): past
        the three sightings the old cap allowed, each close is followed by the same incident
        reopening, and its closes are one record on it."""
        from modules.heal import incidents
        from modules.heal import triggers as T

        rounds = 6
        for n in range(rounds):
            T.from_alerts("grafana-alerts", stores["alerts"])
            (inc,) = [i for i in incidents.read(NET)["incidents"]
                      if i.get("state") in incidents.OPEN_STATES and i["device"] == "r7"]
            assert inc["id"] == OLD_R7, (n, inc["id"])
            incidents.close(NET, inc["id"], f"closed by the test, round {n}")
        T.from_alerts("grafana-alerts", stores["alerts"])
        r7 = [i for i in incidents.read(NET)["incidents"] if i["device"] == "r7"
              and (i.get("state") in incidents.OPEN_STATES
                   or "closed by the test" in (i.get("closed_why") or ""))]
        assert [i["id"] for i in r7] == [OLD_R7], "one incident, never a new one per close"
        assert r7[0]["state"] in incidents.OPEN_STATES
        assert r7[0]["resighted_seen"] == rounds + 1
        assert [g["closed_why"] for g in r7[0]["resighted"][1:]] == [
            f"closed by the test, round {n}" for n in range(rounds)]

    def test_a_close_on_its_fix_is_never_reopened_by_its_alert(self, stores):
        """The operator's item 4 (2026-11-15) holds: an incident closed on its fix's verified
        check stays closed while its alert catches up (Needs attention says it past the
        bound)."""
        from modules.heal import incidents
        from modules.heal import triggers as T

        T.from_alerts("grafana-alerts", stores["alerts"])
        incidents.close(NET, OLD_R7, "nothing: fixed by the test", fixed={"run": "run-1"})
        T.from_alerts("grafana-alerts", stores["alerts"])
        (old,) = [i for i in incidents.read(NET)["incidents"] if i["id"] == OLD_R7]
        assert old["state"] == "closed" and old["resighted_seen"] == 1
        assert not [i for i in incidents.read(NET)["incidents"]
                    if i.get("state") in incidents.OPEN_STATES and i["device"] == "r7"]

    def test_a_device_in_another_open_incident_takes_the_alert_there(self, stores):
        """One incident per device: with r7 in another open incident, the closed one is not
        reopened beside it; the alert joins the open one."""
        from modules.heal import incidents
        from modules.heal import triggers as T

        other = incidents.sight(NET, "r7", {
            "kind": "config_change", "key": "cfg:test", "epoch": 1.0, "at": "", "source": "t",
            "words": "a change by the test"})["incident"]
        T.from_alerts("grafana-alerts", stores["alerts"])
        (old,) = [i for i in incidents.read(NET)["incidents"] if i["id"] == OLD_R7]
        (now,) = [i for i in incidents.read(NET)["incidents"]
                  if i.get("state") in incidents.OPEN_STATES and i["device"] == "r7"]
        assert old["state"] == "closed" and "resighted" not in old
        assert now["id"] == other and any(t["key"].startswith("alert:") for t in now["triggers"])

    def test_r6s_withdrawn_heal_is_cleared_not_waiting_for_a_person(self, stores):
        row = next(r for r in listed()["rows"] if r["id"] == R6)
        assert (row["state"], row["resolved"]) == ("cleared", True), row


class TestTheInvariantBothWays:
    def test_before_the_episode_is_sighted_again(self, stores):
        """On the stores as they were: no row links a resolved incident (the old r7 can't-fix
        row goes), and every incident needing a person is linked (r4's hold by its decision)."""
        got = agreement(stores)
        assert R4 in got["needs"], "the population holds an incident that needs a person"
        assert got["unlinked"] == [] and got["wrong_links"] == [], got
        assert OLD_R7 not in got["links"] and R6 not in got["needs"]
        assert got["links"][R4] == ["heal:hd-9efee321a309"], "linked by its own hold"

    def test_after_it_is_sighted_again(self, stores):
        from modules.heal import triggers as T

        T.from_alerts("grafana-alerts", stores["alerts"])
        got = agreement(stores)
        (r7,) = [i for i in got["needs"] if i not in (R4,)]
        assert got["unlinked"] == [] and got["wrong_links"] == [], got
        assert got["links"][r7] == [STREAM_ROW["id"]], "the lost streams' row opens it"

    def test_an_incident_no_row_names_takes_a_row_of_its_own(self, stores):
        """The other direction by construction: with the hold's row gone (its link removed),
        r4's open incident still has a row, its own, opening its page."""
        from modules import attention as A

        rows = [r for r in attention_rows(stores) if r["id"] != "heal:hd-9efee321a309"]
        again = A._incidents_agree([dict(r, incident_page=None) if r.get("kind") == "incident"
                                    else r for r in rows], NET)
        own = [r for r in again if (r["source"], r["kind"]) == ("heal", "incident")]
        assert [r["incident_page"]["id"] for r in own] == [R4]
        assert own[0]["action"]["href"].endswith(R4) or R4 in own[0]["action"]["href"]


#: r6's can't-fix at its program's size (guard 12), and the nothing-to-heal decision on r6 three
#: minutes later (both in tonight's stores).
R6_CANT, R6_NOTHING = "hi-8aa7c67f6ccb", "hd-40fcac9a6ac1"


def rolled_back(fx) -> None:
    """r6's can't-fix made an act that sent its program and rolled back (C3499's case: an
    incident closed after an act whose verify did not pass), as the act's rows record one."""
    entry = next(e for e in fx["steplog"] if e["incident"] == R6_CANT)
    entry["outcome"] = "rolled_back"
    entry["steps"] = list(entry["steps"]) + [
        {"row": "act", "decision": "hd-71a408400d0e", "step": "apply", "result": "ok",
         "at": "2026-11-14T16:44:00Z"},
        {"row": "act", "decision": "hd-71a408400d0e", "step": "record",
         "result": "rolled_back", "at": "2026-11-14T16:44:30Z"}]


class TestALaterDecisionClearsBoth:
    """C3499: an incident closed after an act whose verify did not pass needs a person, until a
    later decision on its device finds nothing to heal (or heals it): then its Needs attention
    row leaves and its page and the Incidents list say cleared, by one rule
    (`decisions.later_done`)."""

    def test_cleared_on_both_after_the_later_decision(self, stores):
        rolled_back(stores)
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_CANT]
        assert (row["state"], row["resolved"]) == ("cleared", True), row
        got = agreement(stores)
        assert R6_CANT not in got["links"] and R6_CANT not in got["needs"], got
        assert got["unlinked"] == [] and got["wrong_links"] == [], got

    def test_without_it_both_say_a_person_is_needed(self, stores):
        """The control: the same act with no later decision on r6 needs a person on both."""
        rolled_back(stores)
        stores["decisions"][:] = [d for d in stores["decisions"] if d["id"] != R6_NOTHING]
        stores["steplog"][:] = [e for e in stores["steplog"]
                                if e["incident"] != "hi-1da999748848"]
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_CANT]
        assert (row["state"], row["resolved"]) == ("needs_person", False), row
        got = agreement(stores)
        assert R6_CANT in got["needs"] and R6_CANT in got["links"], got
        assert got["unlinked"] == [] and got["wrong_links"] == [], got

    def test_the_incident_page_says_cleared_too(self, stores, monkeypatch):
        from modules import incident_page as IP
        from modules.heal import steplog

        rolled_back(stores)
        monkeypatch.setattr(steplog, "incident", lambda net, iid: next(
            (e for e in stores["steplog"] if e["incident"] == iid), None))
        found = IP.resolve(NET, R6_CANT)
        assert found["entry"][IP.LATER_DONE] > found["entry"]["epoch"]
        assert IP.state_of(found["incident"], found["entry"], found["decisions"]) == "cleared"


#: r1's can't-fix, closed (tonight's stores): the incident pruned below.
R1_PRUNED = "hi-23b4fd6dcdf1"


def pruned(fx, monkeypatch, iid: str = R1_PRUNED, at_cap: bool = True) -> None:
    """*iid*'s record gone from its store, as `incidents._move` prunes a closed one past the
    newest `CLOSED_KEPT` (its step log and decisions kept); *at_cap*: the store holds as many
    closed incidents as it keeps (it is pruning), else one fewer (C4519)."""
    from modules.heal import incidents

    held = [i for i in fx["incidents"] if i["id"] != iid]
    closed = sum(1 for i in held if i.get("state") == "closed")
    monkeypatch.setattr(incidents, "CLOSED_KEPT", closed if at_cap else closed + 1)
    with open(incidents.path(NET), "w", encoding="utf-8") as fh:
        json.dump({"version": incidents.VERSION, "incidents": held}, fh)


class TestAClosedIncidentPastTheOnesKept:
    """C4519: an incident closed at can't fix stays closed once its record is pruned from the
    store (`incidents.CLOSED_KEPT`); found by its step log alone, it read "needs a person" and
    came back on Needs attention (fifteen of Default's, closed 2026-11-08, on 2026-12-12)."""

    def test_kept_it_is_cleared(self, stores):
        """The premise: the same incident, its record kept, is closed and cleared on both."""
        (row,) = [r for r in listed()["rows"] if r["id"] == R1_PRUNED]
        assert (row["state"], row["resolved"]) == ("cleared", True), row
        assert R1_PRUNED not in agreement(stores)["links"]

    def test_pruned_it_is_cleared_on_both(self, stores, monkeypatch):
        pruned(stores, monkeypatch)
        (row,) = [r for r in listed()["rows"] if r["id"] == R1_PRUNED]
        assert (row["state"], row["resolved"]) == ("cleared", True), row
        got = agreement(stores)
        assert R1_PRUNED not in got["links"] and R1_PRUNED not in got["needs"], got
        assert got["unlinked"] == [] and got["wrong_links"] == [], got

    def test_a_store_below_its_cap_does_not_explain_the_absence(self, stores, monkeypatch):
        """The control: a record missing from a store that is not pruning was not pruned, so
        its step log's can't-fix still leaves it to a person."""
        pruned(stores, monkeypatch, at_cap=False)
        (row,) = [r for r in listed()["rows"] if r["id"] == R1_PRUNED]
        assert (row["state"], row["resolved"]) == ("needs_person", False), row

    def test_an_unreadable_store_explains_nothing(self, stores, monkeypatch):
        from modules.heal import incidents

        pruned(stores, monkeypatch)
        with open(incidents.path(NET), "w", encoding="utf-8") as fh:
            fh.write('{"version": 1, "incidents": [')
        got = listed()
        assert got["unreadable"], got
        (row,) = [r for r in got["rows"] if r["id"] == R1_PRUNED]
        assert row["state"] == "needs_person", row

    def test_the_incident_page_says_cleared_too(self, stores, monkeypatch):
        from modules import incident_page as IP
        from modules.heal import steplog

        pruned(stores, monkeypatch)
        monkeypatch.setattr(steplog, "incident", lambda net, iid: next(
            (e for e in stores["steplog"] if e["incident"] == iid), None))
        found = IP.resolve(NET, R1_PRUNED)
        assert found["incident"] is None and found["entry"][IP.PAST_KEPT]
        assert IP.state_of(found["incident"], found["entry"], found["decisions"]) == "cleared"


#: r6's incident whose act was withdrawn (the capture's only act that did not pass).
R6_ACT = "hi-22823de626cc"
#: A fix verified on the device, as `detect.verified_fix` keeps it on a closed record.
FIXED = {"run": "20261117T014400000000Z-" + "0" * 32, "attempt": 1,
         "operation": "a saved script", "device": "r6", "epoch": 1763343840,
         "at": "2026-11-17T01:44:00Z"}


def failed_act(fx, iid: str = R6_ACT) -> None:
    """*iid*'s last act ended with its verify failed: the capture holds none, so its withdrawn
    act's record step says ``verify_failed`` and its entry says it sent (the one edit each)."""
    e = next(x for x in fx["steplog"] if x.get("incident") == iid)
    rec = next(s for s in reversed(e["steps"])
               if s.get("row") == "act" and s.get("step") == "record")
    rec["result"] = "verify_failed"
    e.update(outcome="verify_failed", sent=True)


def pruned_by_the_store(fx, monkeypatch, iid: str = R6_ACT, fixed=None, before=()) -> dict:
    """*iid* pruned by the store's own pruning (`incidents._mutate`), its record the oldest
    closed and carrying *fixed*, with `CLOSED_KEPT` one fewer than the closed records; the
    store holding the tombstones *before* already. Which record goes is pinned to *iid*
    (premise corrected, C4582: the store now prunes the oldest of the most repeated, which
    `TestTheMostRepeatedArePrunedFirst` holds; these tests are about the tombstone)."""
    from modules.heal import incidents

    held = [dict(i) for i in fx["incidents"]]
    rec = next(i for i in held if i["id"] == iid)
    if fixed:
        rec["fixed"] = dict(fixed)
    held = [rec] + [i for i in held if i["id"] != iid]
    with open(incidents.path(NET), "w", encoding="utf-8") as fh:
        json.dump({"version": incidents.VERSION, "incidents": held,
                   "pruned": list(before)}, fh)
    monkeypatch.setattr(incidents, "CLOSED_KEPT",
                        sum(1 for i in held if i.get("state") == "closed") - 1)
    monkeypatch.setattr(incidents, "pruned_first",
                        lambda closed, n: [i for i in closed if i["id"] == iid][:n])
    incidents._mutate(NET, lambda doc: None)
    got = incidents.read(NET)
    assert iid not in {i["id"] for i in got["incidents"]}, "pruned"
    return got


class TestTheMostRepeatedArePrunedFirst:
    """C4582: past `CLOSED_KEPT` the store pruned the oldest closed incident of all, so one
    noisy alert (196 of Default's 200, two switches' "Critical syslog received") pushed every
    other incident out within 5.7 days. Now the oldest of the most repeated goes first."""

    @staticmethod
    def _inc(n, device, rule, kind="alert"):
        return {"id": f"hi-{n:012x}", "state": "closed", "device": device, "network": NET,
                "opened_at": "2026-12-13T15:22:00Z", "closed_at": "2026-12-13T15:30:00Z",
                "triggers": [{"kind": kind, "rule": rule}]}

    def _closed(self):
        return ([self._inc(0, "r1", "BGP session down")]
                + [self._inc(n, "s1", "Critical syslog received") for n in range(1, 6)]
                + [self._inc(6, "r2", "", kind="drift")])

    def test_a_repeating_alert_crowds_out_only_itself(self):
        from modules.heal import incidents
        gone = incidents.pruned_first(self._closed(), 2)
        assert [i["id"] for i in gone] == ["hi-000000000001", "hi-000000000002"]

    def test_with_no_repeats_the_oldest_go_as_before(self):
        from modules.heal import incidents
        closed = [self._inc(n, f"r{n}", "BGP session down") for n in range(4)]
        assert [i["id"] for i in incidents.pruned_first(closed, 2)] == [
            "hi-000000000000", "hi-000000000001"]

    def test_the_store_prunes_by_it(self, stores, monkeypatch):
        from modules.heal import incidents
        with open(incidents.path(NET), "w", encoding="utf-8") as fh:
            json.dump({"version": incidents.VERSION, "incidents": self._closed(),
                       "pruned": []}, fh)
        monkeypatch.setattr(incidents, "CLOSED_KEPT", 5)
        incidents._mutate(NET, lambda doc: None)
        got = incidents.read(NET)
        assert [i["id"] for i in got["incidents"]] == [
            "hi-000000000000", "hi-000000000003", "hi-000000000004", "hi-000000000005",
            "hi-000000000006"]
        assert [t["id"] for t in got["pruned"]] == ["hi-000000000001", "hi-000000000002"]


class TestAPrunedIncidentReadsAsItsRecordRead:
    """C4524: r6's incident, closed with its fix verified, was pruned from Default's store
    (2026-12-12 16:05 UTC, a newer close past the 200 kept) and came back as Needs a person:
    found by its step log alone, whose last act had failed before the fix, `state_of` read the
    act before C4519's pruned rule. A pruned record now leaves its tombstone, read as its
    record; one pruned before tombstones reads C4519's way, before any act."""

    def test_kept_with_its_fix_it_is_fixed(self, stores, monkeypatch):
        """The control: the record as kept, closed with its fix, after a failed act."""
        from modules.heal import incidents

        failed_act(stores)
        held = [dict(i, fixed=dict(FIXED)) if i["id"] == R6_ACT else i
                for i in stores["incidents"]]
        with open(incidents.path(NET), "w", encoding="utf-8") as fh:
            json.dump({"version": incidents.VERSION, "incidents": held}, fh)
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_ACT]
        assert (row["state"], row["resolved"]) == ("fixed", True), row

    def test_pruned_before_tombstones_after_a_failed_act_it_is_cleared_on_both(
            self, stores, monkeypatch):
        failed_act(stores)
        pruned(stores, monkeypatch, R6_ACT)
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_ACT]
        assert (row["state"], row["resolved"]) == ("cleared", True), row
        got = agreement(stores)
        assert R6_ACT not in got["links"] and R6_ACT not in got["needs"], got
        assert got["unlinked"] == [] and got["wrong_links"] == [], got

    def test_the_store_leaves_a_tombstone_read_as_its_record(self, stores, monkeypatch):
        from modules.heal import incidents

        failed_act(stores)
        got = pruned_by_the_store(stores, monkeypatch, fixed=FIXED)
        (tomb,) = [t for t in got["pruned"] if t["id"] == R6_ACT]
        assert (tomb["state"], tomb["fixed"], tomb["device"]) == ("closed", FIXED, "r6"), tomb
        assert set(tomb) <= set(incidents.TOMBSTONE_KEYS), set(tomb)
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_ACT]
        assert (row["state"], row["resolved"]) == ("fixed", True), row
        assert not row["only_log"]

    def test_a_tombstone_with_no_fix_after_a_failed_act_still_needs_a_person(
            self, stores, monkeypatch):
        """As its kept record read (C4084: closed but not confirmed stays a person's)."""
        failed_act(stores)
        pruned_by_the_store(stores, monkeypatch)
        (row,) = [r for r in listed()["rows"] if r["id"] == R6_ACT]
        assert (row["state"], row["resolved"]) == ("needs_person", False), row

    def test_the_incident_page_reads_the_tombstone(self, stores, monkeypatch):
        from modules import incident_page as IP
        from modules.heal import steplog

        failed_act(stores)
        pruned_by_the_store(stores, monkeypatch, fixed=FIXED)
        monkeypatch.setattr(steplog, "incident", lambda net, iid: next(
            (e for e in stores["steplog"] if e["incident"] == iid), None))
        found = IP.resolve(NET, R6_ACT)
        assert found["found"] == "page" and found["incident"]["fixed"] == FIXED
        assert not found["entry"].get(IP.PAST_KEPT)
        assert IP.state_of(found["incident"], found["entry"], found["decisions"]) == "fixed"

    def test_tombstones_are_bounded(self, stores, monkeypatch):
        from modules.heal import incidents

        old = {"id": "hi-000000000000", "state": "closed"}
        monkeypatch.setattr(incidents, "PRUNED_KEPT", 2)
        got = pruned_by_the_store(stores, monkeypatch, before=[old])
        assert [t["id"] for t in got["pruned"]] == ["hi-000000000000", R6_ACT], "kept, in order"
        monkeypatch.setattr(incidents, "PRUNED_KEPT", 1)
        got = pruned_by_the_store(stores, monkeypatch, before=[old])
        assert [t["id"] for t in got["pruned"]] == [R6_ACT], "the newest kept"


class TestAcknowledgedOnBoth:
    def test_an_acknowledged_hold_is_acknowledged_on_incidents_too(self, stores, monkeypatch):
        from modules import acknowledgements as ACK
        from modules import attention as A
        from modules import incidents_list

        ack = {"row": "heal:hd-9efee321a309", "event": "hd-9efee321a309",
               "by": "operator@example.net", "why": "adopting r4's change tomorrow",
               "at": "2026-11-14T17:30:00Z"}
        monkeypatch.setattr(ACK, "read", lambda: {"state": "ok", "rows": [ack]})
        monkeypatch.setattr(ACK, "current", lambda rows: list(rows))
        page = incidents_list.page(NET, "open")
        (r4,) = [r for g in page["groups"] for r in g["rows"] if r["id"] == R4]
        assert "Acknowledged by" in r4["acknowledged"] and "tomorrow" in r4["acknowledged"]
        shown, acked, _ = A._without_acknowledged(attention_rows(stores),
                                                  ({"state": "ok", "rows": [ack]}, [ack]))
        assert [a["id"] for a in acked] == [ack["row"]]
        assert R4 not in {(r.get("incident_page") or {}).get("id") for r in shown}
