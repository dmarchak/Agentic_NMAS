"""What opened near a fix after it ran (C3107; `modules/heal/after_fix.py`): a fix's own verify
asks only whether its problem is gone, so a problem it made beside it was on no screen of the fix
and its run was saved as Automatic all the same.

The world is tests/test_fix_choice.py's `walk`: the s1 walk's captured incident in Lab's stores,
runs written by the operations' own record writer, incidents opened by the incidents store's own
writer (`incidents.sight`), and committed intent planted as two devices cabled by one network, in
IPv4 and in IPv6, with a third on none. No device, no AI call.

- A new problem on the device, or on one cabled to it, from the fix's start until ten minutes
  after its end is named; one on a device that is not cabled, outside that time, or the incident
  the fix was for, is not.
- An Automatic fix does not run by itself again while a problem its last run may have made is open.
- Nothing yet is never drawn as nothing, and a record not read is neither.
- A fix is not saved as Automatic while such a problem is open; a Dry run is; once it closes, it is.
- The Fixed card holds which of these it is.
"""
import pytest

from modules.heal import after_fix as AF
from modules.heal import incidents as HI
from modules.nsot import saved_plans as S
from tests.test_fix_choice import (AFTER, HX, NET, PERSON, card_html, field, ran, text,
                                   walk)  # noqa: F401 (the fixture)
from tests.test_saved_plans import FILLS, MATCH, WHO, store  # noqa: F401 (the fixture)

END = AFTER + 30
LINKS = {"ipv4": ("192.0.2.1 255.255.255.252", "192.0.2.2 255.255.255.252",
                  "198.51.100.1 255.255.255.252"),
         "ipv6": ("2001:db8:1::1/64", "2001:db8:1::2/64", "2001:db8:9::1/64")}


def _host(address: str) -> dict:
    iface = {"name": "GigabitEthernet0/1"}
    if ":" in address:
        iface["ipv6"] = [address]
    else:
        iface["ipv4"] = address
    return {"interfaces": [iface]}


def cabled(monkeypatch, family="ipv4", error=""):
    """Lab's committed intent: s1 and core1 on one network, far1 on another."""
    from modules import neighbours as N
    asked = []
    intents = dict(zip(("s1", "core1", "far1"), map(_host, LINKS[family])))

    def committed(_repo):
        asked.append(1)
        return ({}, error) if error else (intents, "")
    monkeypatch.setattr("modules.nsot.repo.has_repository", lambda _d: True)
    monkeypatch.setattr(N, "committed_intents", committed)
    return asked


def opens(device: str, at: float, words="BGP session down") -> str:
    """An incident on *device*, opened at *at* by the store's own writer: its id."""
    got = HI.sight(NET, device, {"kind": "alert", "key": f"{device}-{at}", "words": words,
                                 "epoch": at, "at": HI._iso(at)}, now=at)
    return got["incident"]


def asked(now=END + 5000, **kw):
    return AF.read(NET, "s1", AFTER, END, now=now, **kw)


class TestWhatOpenedNearIt:
    @pytest.mark.parametrize("family", ["ipv4", "ipv6"])
    def test_a_neighbours_new_problem_is_named_and_an_uncabled_devices_is_not(
            self, walk, monkeypatch, family):  # noqa: F811
        cabled(monkeypatch, family)
        opens("far1", END + 60)
        assert asked(incident=walk["iid"])["state"] == "clear"
        iid = opens("core1", END + 90)
        got = asked(incident=walk["iid"])
        assert (got["state"], got["open"], got["more"]) == ("new", 1, 0)
        (n,) = got["new"]
        assert (n["incident"], n["device"], n["words"], n["open"]) == (
            iid, "core1", "BGP session down", True)
        assert n["at"] == HI._iso(END + 90) and iid in n["href"]

    @pytest.mark.parametrize("at, state", [(AFTER - 1, "clear"), (AFTER + 1, "new"),
                                           (END + AF.WATCH_S, "new"),
                                           (END + AF.WATCH_S + 1, "clear")])
    def test_only_from_its_start_to_ten_minutes_after_its_end(self, walk, monkeypatch, at,  # noqa: F811
                                                              state):
        cabled(monkeypatch)
        opens("core1", at)
        assert asked(incident=walk["iid"])["state"] == state

    def test_the_incident_it_was_for_is_never_its_own_harm(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        began = AF._began(HI.read(NET)["incidents"][0])
        got = AF.read(NET, "s1", began - 5, began + 30, incident=walk["iid"], now=began + 9999)
        assert got["state"] == "clear"
        assert AF.read(NET, "s1", began - 5, began + 30, now=began + 9999)["state"] == "new"

    def test_nothing_yet_is_watched_until_then_never_clear(self, walk, monkeypatch):  # noqa: F811
        looked = cabled(monkeypatch)
        got = asked(now=END + 60, incident=walk["iid"])
        assert (got["state"], got["until"]) == ("watching", HI._iso(END + AF.WATCH_S))
        assert asked(now=END + AF.WATCH_S, incident=walk["iid"])["state"] == "clear"
        assert looked == [], "no other device's incident in the time: intent is not read"

    def test_one_that_reopened_is_dated_by_its_reopening(self, walk, monkeypatch):  # noqa: F811
        """An alert of a problem closed before the fix that fires again after it is new."""
        cabled(monkeypatch)
        iid = opens("core1", AFTER - 500)
        HI.close(NET, iid, "its session is back", AFTER - 400)
        assert asked(incident=walk["iid"])["state"] == "clear"
        HI.sight(NET, "core1", {"kind": "alert", "key": "again", "words": "BGP session down",
                                "epoch": END + 60, "at": HI._iso(END + 60), "reopens": iid},
                 now=END + 60)
        assert [n["incident"] for n in asked(incident=walk["iid"])["new"]] == [iid]

    def test_what_could_not_be_read_is_neither(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch, error="1 document did not parse")
        opens("core1", END + 90)
        got = asked(incident=walk["iid"])
        assert got["state"] == "unreadable" and "1 document did not parse" in got["why"]
        assert "could not be read" in AF.hold_words(got)
        with open(HI.path(NET), "w", encoding="utf-8") as fh:
            fh.write("{")
        got = asked(incident=walk["iid"])
        assert got["state"] == "unreadable" and "cannot be read" in got["why"]

    def test_a_run_that_kept_no_times_is_not_judged(self, walk):  # noqa: F811
        got = AF.of_run(NET, {"device": "s1"})
        assert got["state"] == "none" and AF.hold_words(got) == ""


class TestItIsNotMadeAutomatic:
    def _save(self, w, **extra):
        base = f"/v2/saved-plans/{w['iid']}"
        drawn = field(card_html(w), "drawn")
        dry = "&dry_run=1" if extra.get("dry_run") else ""
        line = w["client"].get(f"{base}/runs-on?list={NET}&keep_cause=1&keep_port_role=1{dry}",
                               headers=HX).get_data(as_text=True)
        return w["client"].post(f"{base}/save-script?list={NET}", headers=HX, data={
            "name": "Recovery, watched", "keep_cause": "1", "keep_port_role": "1",
            "drawn": drawn, "runs_on": field(line, "runs_on"), **extra})

    def test_while_the_new_problem_is_open_and_is_once_it_closes(self, walk, monkeypatch):  # noqa: F811
        from modules.heal import retry
        monkeypatch.setattr(retry, "run_soon", lambda *a, **kw: None)
        cabled(monkeypatch)
        ran("errdisable-recover")
        iid = opens("core1", END + 90)
        why = ("1 problem that opened on its device or a neighbour after this fix ran is still "
               "open: core1, BGP session down")
        assert why in text(card_html(walk)), text(card_html(walk))[:600]
        r = self._save(walk)
        assert r.status_code == 409, r.status_code
        assert f"Not saved: {why}" in text(r.get_data(as_text=True))
        assert "fix-recovery-watched" not in S.read()["plans"]
        HI.close(NET, iid, "its session is back", END + 400)
        assert "still open" not in text(card_html(walk))
        r = self._save(walk)
        assert r.status_code == 200, text(r.get_data(as_text=True))[:600]
        assert S.read()["plans"]["fix-recovery-watched"]["mode"] == "auto"

    def test_a_dry_run_is_saved_while_it_is_open(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        ran("errdisable-recover")
        opens("core1", END + 90)
        r = self._save(walk, dry_run="1")
        assert r.status_code == 200, text(r.get_data(as_text=True))[:600]
        assert S.read()["plans"]["fix-recovery-watched"]["mode"] == "dry_run"

    def test_the_store_refuses_it_whoever_asks(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        rid = ran("errdisable-recover")
        opens("core1", END + 90)
        with pytest.raises(S.Refused, match="is still open: core1.*Dry run.*nothing was saved"):
            S.save_script(NET, run_id=rid, name="Recovery, watched", match=dict(MATCH),
                          fills=FILLS, incident=walk["iid"], **WHO)


class TestItDoesNotRunByItselfAgain:
    def _fire(self, w, monkeypatch, last, **kw):
        """The walk's Automatic fix fired on its incident, its *last* run on the record, its
        guards open and its runner answered: ``(what it answered, the runs it started)``."""
        from modules import incident_page, problem
        from modules.heal import decide
        started = []
        monkeypatch.setattr(decide, "script_hold", lambda *a, **k: {})
        monkeypatch.setattr(S, "_run_as_job", lambda *a, **k: started.append(a) or {
            "id": "r", "outcome": "rolled_back", "why": "planted"})
        S._track(w["access"], {"id": "t1", "incident": "hi-before", "mode": "auto", "ok": True,
                               "sent": True, "state": "done", "run": last, "at": "x"})
        prob = problem.classify(incident_page.resolve(NET, w["iid"]))
        return S.fire(NET, w["access"], prob, w["iid"], **kw), started

    def test_while_a_problem_its_last_run_may_have_made_is_open(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        last = ran(walk["access"])
        iid = opens("core1", END + 90)
        got, started = self._fire(walk, monkeypatch, last)
        assert started == [] and (got["ok"], got["sent"]) == (False, False)
        assert got["words"].startswith("held: on its last run, 1 problem that opened on its "
                                       "device or a neighbour after this fix ran is still open")
        HI.close(NET, iid, "its session is back", END + 400)
        assert S.last_run_hold(NET, S.scripts(NET)[walk["access"]]) == ""

    def test_it_runs_when_nothing_opened(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        _got, started = self._fire(walk, monkeypatch, ran(walk["access"]))
        assert len(started) == 1


class TestTheFixedCard:
    def _after(self, w) -> dict:
        """What the incident's card holds of it (`section.card_of`); that the page draws it is
        tests/v2_context.py's, on a captured fixed incident."""
        from modules import incident_page
        from modules.fixit import section
        return section.view(NET, incident_page.resolve(NET, w["iid"]), resolved=END,
                            ended="fixed")["card"]["after"]

    def _fixed(self, w, at=AFTER):
        rid = ran(w["access"], at=at)
        S.close_fixed(NET, w["iid"], {"id": rid, "device": "s1",
                                      "interface": "GigabitEthernet1/0"},
                      S.fixes(NET)[w["access"]], PERSON)

    def test_it_holds_nothing_opened_or_names_what_did(self, walk, monkeypatch):  # noqa: F811
        cabled(monkeypatch)
        self._fixed(walk)
        got = self._after(walk)
        assert (got["state"], got["device"], got["minutes"]) == ("clear", "s1", 10)
        iid = opens("core1", END + 90)
        got = self._after(walk)
        assert (got["state"], [n["incident"] for n in got["new"]]) == ("new", [iid])

    def test_inside_the_time_it_says_until_when_it_is_watched(self, walk, monkeypatch):  # noqa: F811
        import time
        cabled(monkeypatch)
        at = time.time() - 60
        self._fixed(walk, at=at)
        got = self._after(walk)
        assert (got["state"], got["until"]) == ("watching", HI._iso(at + 30 + AF.WATCH_S))
