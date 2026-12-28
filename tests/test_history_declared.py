"""Every per-device record is read into the device's History tab, and every operation says
which source reads it (C359; the operator, 2026-10-03: persist's first real run on v2 was
correct and readable NOW, on its result, and not LATER, in History).

- The declaration: every gated route that can change a device or its record (confirm,
  approve, configure; `route_gates.GATES`) is in `operation_stages.HISTORY`, EXACTLY: it names
  the `history_sources.SOURCES` that read its record, or says `n/a:` why no device's record
  is involved, or `MISSING:` why nothing keeps one (counted, only shrinking). Every source is
  named by some operation or says what writes it. History draws every source in the registry.
- The behaviour, through the real routes on test_device_v2's lab (r3): a record planted in
  each source's own store, through its own writer where one exists, is one line in r3's
  History, with who and its full record; a source that raises is said, never a shorter
  timeline.
- End to end: a persist confirmed on the v2 card, its REAL recorder in place, is a line in
  r2's History ("Persisted", by the person, never a rotation), which it was not before.
"""

import json
import os
import re
import time

import pytest

from modules import history_sources as HS
from modules import operation_stages as S
from modules import route_gates as G
from modules.nsot import onboard as _onboard
from tests.test_device_v2 import _get, _text, lab  # noqa: F401 (the fixture)

#: The real recorder, taken before test_persist_screen's lab replaces it with a spy.
REAL_RECORD_NATIVE_PERSIST = _onboard._record_native_persist
KINDS = ("confirm", "approve", "configure")


@pytest.fixture(autouse=True)
def _own_data_dir(tmp_path, monkeypatch):
    """The rotation record, the break-glass log and the hold records live in DATA_DIR,
    which the run shares across tests: each test here plants its own."""
    data = tmp_path / "own-data"
    data.mkdir()
    monkeypatch.setattr("modules.config.DATA_DIR", str(data))


def _now(offset=0):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + offset))


class TestTheDeclaration:
    def test_every_route_that_can_change_a_device_is_declared_exactly(self):
        population = {ep for ep, g in G.GATES.items() if g.kind in KINDS}
        assert len(population) >= 70, len(population)
        assert set(S.HISTORY) == population, (sorted(population - set(S.HISTORY)),
                                              sorted(set(S.HISTORY) - population))

    def test_each_names_sources_history_draws_or_says_why_not(self):
        bad = []
        for ep, value in S.HISTORY.items():
            if isinstance(value, tuple):
                bad += [f"{ep}: {s!r} is no History source" for s in value if s not in HS.SOURCES]
                if not value:
                    bad.append(f"{ep}: names no source")
            elif not (value.startswith(("n/a:", "MISSING:"))
                      and len(value.split(":", 1)[1].split()) >= 3):
                bad.append(f"{ep}: {value!r} is neither sources nor a reason")
        assert bad == []

    def test_the_gaps_are_counted_and_only_shrink(self):
        missing = [ep for ep, v in S.HISTORY.items() if isinstance(v, str) and v.startswith("MISSING:")]
        assert len(missing) == S.HISTORY_MISSING_CEILING, missing

    def test_every_source_is_named_by_an_operation_or_says_what_writes_it(self):
        named = {s for v in S.HISTORY.values() if isinstance(v, tuple) for s in v}
        unclaimed = set(HS.SOURCES) - named - set(S.WRITTEN_ELSEWHERE)
        assert unclaimed == set(), unclaimed
        assert set(S.WRITTEN_ELSEWHERE) <= set(HS.SOURCES)

    def test_history_draws_every_source_in_the_registry(self, lab, monkeypatch):  # noqa: F811
        asked = []
        fake = {name: (lambda n: lambda ctx: asked.append(n) or
                       {"events": [], "errors": [], "cut": []})(name) for name in HS.SOURCES}
        monkeypatch.setattr(HS, "SOURCES", fake)
        # One whose every kind is shown only when asked is read only then (C1793): its rows
        # would be left out, and its cut would say the page stopped short.
        hidden = [n for n in fake if set(HS.SOURCE_KINDS.get(n) or ["shown"])
                  <= set(HS.HIDDEN_UNLESS_ASKED)]
        assert hidden == ["endpoint_moves"]
        _get(lab, "/v2/device/r3/history")
        assert asked == [n for n in fake if n not in hidden], \
            "History asks every source, in the registry's order"
        asked.clear()
        _get(lab, "/v2/device/r3/history?kind=endpoints")
        assert asked == hidden, "each hidden one is asked by its own filter"

    def test_a_source_that_raises_is_said(self, lab, monkeypatch):  # noqa: F811
        def boom(ctx):
            raise ValueError("planted")
        monkeypatch.setitem(HS.SOURCES, "rotation", boom)
        from tests.test_committed_before_p1 import _left
        kept = _left(lab)
        text = _text(_get(lab, "/v2/device/r3/history")[1])
        assert _left(lab) == kept, "drawing History committed, wrote the tree or started"
        assert "the rotation record could not be read (ValueError: planted)" in text


def _history(lab):  # noqa: F811
    return _get(lab, "/v2/device/r3/history")[1]


def _bytes(*paths):
    """Each record's bytes, by path: History reads its sources and writes none of them."""
    out = {}
    for path in paths:
        with open(path, "rb") as fh:
            out[path] = fh.read()
    return out


class TestEachSourceReachesTheTab:
    def test_a_persist_and_a_rotation(self, lab):  # noqa: F811
        from modules.nsot import credential_rotation as cr
        REAL_RECORD_NATIVE_PERSIST("r3", {"ok": True, "detail": "read back"},
                                   "operator@example.com", via="device page", list_name="Lab")
        cr.record_outcome("rotate", {"device": "r3", "actor": "alex@example.com",
                                     "state": cr.REVERTED, "via": "device page",
                                     "steps": [{"name": "push", "ok": True},
                                               {"name": cr.VERIFY, "ok": False,
                                                "error": "the fresh login was refused"}]}, list_name="Lab")
        kept = _bytes(cr._rotation_record_path())
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History wrote the rotation record"
        assert "Persisted: the startup config carries the running credential" in html
        assert "Rotation: reverted" in html and "stopped at verify" in html
        assert re.search(r'badge-danger[^>]*>[^<]*rotation', html), "a failed rotation is danger"
        assert "the fresh login was refused" in html, "the full record opens under the line"

    def test_a_retry_an_onboarding_run_and_an_intent_commits_person(self, lab):  # noqa: F811
        from modules.nsot import hostvars
        path = os.path.join(lab["repo"], hostvars.RETRY_LOG_REL)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            json.dump([{"device": "r3", "at": _now(), "actor": "alex@example.com",
                        "reason": "the neighbour was down for maintenance", "note": "OSPF lost"}], fh)
        with open(_onboard.runs_path(lab["repo"]), "a") as fh:
            fh.write(json.dumps({"device": "r3", "at": _now(), "actor": "alex@example.com",
                                 "kind": "verify", "ok": True, "promoted": True,
                                 "golden_commit": "abc123", "steps": ["rotate", "persist"]}) + "\n")
        kept = _bytes(path, _onboard.runs_path(lab["repo"]))
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History wrote a record it read"
        assert "Retry authorised after a rollback" in html
        assert "the neighbour was down for maintenance" in html
        assert "Onboarding verify: done" in html

    def test_a_heartbeat_re_measure_naming_the_device(self, lab):  # noqa: F811
        """C360: `heartbeat_apply` kept `heartbeat_rules.jsonl` and nothing drew it."""
        from modules import heartbeat_windows as hw
        with open(hw._record_path(), "a") as fh:
            fh.write(json.dumps({"at": _now(), "actor": "alex@example.com", "fingerprint": "f",
                                 "path": "/tmp/nmas-heartbeat.yaml", "changes": 2,
                                 "windows": {"r3": 767, "elsewhere-9": 800}}) + "\n")
        kept = _bytes(hw._record_path())
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History wrote the heartbeat record"
        assert "Heartbeat windows re-measured: 2 changed" in html
        assert "767 s" in html and "elsewhere-9" not in html, "only this device's window"

    def test_every_acknowledgeable_kind_is_drawn_on_the_device(self, lab):  # noqa: F811
        """EVERY kind Needs attention acknowledges (`attention.ACKNOWLEDGED_HERE`) is drawn in
        its device's History (C433, 2026-10-05: the first band acknowledgement, s3's discards,
        was recorded and drawn nowhere). This test missed it because it planted ONE kind,
        a repeated authorisation; it now plants every declared kind, so a new one without a
        reader fails here."""
        from modules import acknowledgements
        from modules.attention import ACKNOWLEDGED_HERE
        planted = []
        for source, kind in sorted(ACKNOWLEDGED_HERE):
            key = f"{source}/{kind}"
            if key in HS.DRAWN_ELSEWHERE:
                continue          # drawn on its own event (a restart): its own test
            band = {"band": 3.24, "value": 3.19} if key == "grafana/series" else {}
            row = ("authorisations:Lab:r3:planted" if source == "authorisations"   # its real shape
                   else f"{source}:planted:{kind}")
            acknowledgements.record(row, _now(), why="planted",
                                    by="alex@example.com", verified="person", kind=key,
                                    what=f"planted {key}", devices=["r3"], **band)
            planted.append(key)
        assert len(planted) >= 3, planted
        kept = _bytes(acknowledgements._path())
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History wrote an acknowledgement"
        missing = [k for k in planted if f"planted {k}" not in html]
        assert not missing, f"acknowledged kinds History does not draw: {missing}"
        assert "Acknowledged within its band: planted grafana/series" in html

    def test_an_older_band_acknowledgement_finds_its_device_by_address(self, lab):  # noqa: F811
        """Recorded before acknowledgements carried their devices: the alert's `instance`,
        through the list's inventory (r3 is 10.255.1.13 in this lab)."""
        from modules import acknowledgements
        acknowledgements.record("grafana:series:uid1|ifDescr=Gi1,instance=10.255.1.13", "uid1|x",
                                why="known issue", by="alex@example.com", verified="person",
                                kind="grafana/series", what="Interface output discards on r3",
                                band=3.24, value=3.19)
        kept = _bytes(acknowledgements._path())
        assert "Acknowledged within its band: Interface output discards on r3" in _history(lab)
        assert _bytes(*kept) == kept, "finding the device by address rewrote the acknowledgement"

    def test_a_scheduled_job_s_acknowledgement_is_the_installation_s_history(self, lab):  # noqa: F811
        """C3140: a scheduled job's failed run, acknowledged on Needs attention, names no
        device; the network's History lists it, and so does its withdrawal, while a device's
        timeline and a deviceless row of a network's own source do not."""
        from modules import acknowledgements
        from modules.nsot import listref
        made = acknowledgements.record("scheduled_jobs:mutation-nightly.yml", "4711",
                                       why="the fix is on main", by="alex@example.com",
                                       verified="person", kind="scheduled_jobs/failed",
                                       what="The scheduled job mutation-nightly failed")
        acknowledgements.withdraw("scheduled_jobs:mutation-nightly.yml", "4711", made["at"],
                                  why="the job failed again on its next scheduled run",
                                  by="alex@example.com", verified="person")
        acknowledgements.record("grafana:series:uid9|instance=192.0.2.99", "uid9|x",
                                why="no device", by="alex@example.com", verified="person",
                                kind="grafana/series", what="A planted alert of no device")
        ref = listref.resolve("Lab")
        titles = [e["what"] for e in HS.timeline(ref, kinds=["acknowledged"])["events"]]
        assert "Acknowledged: The scheduled job mutation-nightly failed" in titles, titles
        assert ("Acknowledgement withdrawn: The scheduled job mutation-nightly failed"
                in titles), titles
        assert not any("A planted alert of no device" in t for t in titles), titles
        on_r3 = [e["what"] for e in HS.timeline(ref, device="r3",
                                                 kinds=["acknowledged"])["events"]]
        assert not any("mutation-nightly" in t for t in on_r3), on_r3

    def test_a_window_says_how_its_planner_was_verified(self, lab):  # noqa: F811
        """C3023: a window declared by a verified person through Mercury draws their name; one
        recorded where nobody was verified (a background caller) says so beside the name."""
        from modules import restarts
        r = lab["client"].post("/restarts/planned", json={
            "devices": ["r3"], "list": "Lab", "minutes": 10, "why": "IOS-XE upgrade"})
        assert r.status_code == 200, r.get_data(as_text=True)
        assert r.get_json()["record"]["by_verified"] == "access", r.get_json()["record"]
        quiet = restarts.record_planned(["r3"], time.time(), time.time() + 600,
                                        "alex@example.com", "a background caller", "test",
                                        list_name="Lab")
        assert quiet["ok"] and quiet["record"]["by_verified"] == "none", quiet
        rows = [w for w in restarts.planned_rows() if w.get("list") == "Lab"]
        assert sorted(w["by_verified"] for w in rows) == ["access", "none"], rows
        text = _text(_history(lab))
        assert "alex@example.com (not verified)" in text, text[:3000]
        person = r.get_json()["record"]["by"]
        assert f"{person} (" not in text, text[:3000]

    def test_a_window_an_acknowledgement_and_a_breakglass_export(self, lab):  # noqa: F811
        from modules import acknowledgements, config, restarts
        assert restarts.record_planned(["r3"], time.time(), time.time() + 600,
                                       "alex@example.com", "IOS-XE upgrade", "test",
                                       list_name="Lab")["ok"]
        acknowledgements.record("authorisations:Lab:r3:shutdown", _now(), why="planned work",
                                by="alex@example.com", verified="person",
                                kind="repeated_authorisation", what="shutdown authorised 3 times")
        with open(os.path.join(config.DATA_DIR, "breakglass_exports.jsonl"), "a") as fh:
            fh.write(json.dumps({"at": time.time(), "list": "Lab", "actor": "alex@example.com",
                                 "via": "browser", "devices": {"r3": "d1"},
                                 "key_fingerprint": "fp"}) + "\n")
        kept = _bytes(os.path.join(config.DATA_DIR, "breakglass_exports.jsonl"),
                      acknowledgements._path())
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History wrote a record it read"
        assert "Planned-restart window declared" in html and "IOS-XE upgrade" in html
        assert "Acknowledged: shutdown authorised 3 times" in html
        assert "Emergency access backup exported (1 device)" in html

    def test_an_interrupted_hold_and_an_approval(self, lab):  # noqa: F811
        """C708: the retired freshness gate's authorisations left History with its tab (the
        host held none)."""
        from modules import config
        from modules.nsot import listref
        folder = os.path.join(config.DATA_DIR, "device_ops", "lab")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "interrupted.jsonl"), "a") as fh:
            fh.write(json.dumps({"record": {"device": "r3", "list": "Lab", "operation": "deploy",
                                            "actor": "alex@example.com", "started": time.time(),
                                            "pid": 4242, "progress": {"step": "push"}},
                                 "found_at": time.time()}) + "\n")
        qpath = os.path.join(listref.resolve("Lab").data_dir, "approval_queue.json")
        with open(qpath, "w") as fh:
            json.dump([{"id": "q1", "device_hostname": "r3", "action_type": "revert_to_golden",
                        "status": "approved", "created_at": "2026-10-03 01:00:00",
                        "resolved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "resolved_by": "alex@example.com", "context": "drift answered"}], fh)
        kept = _bytes(os.path.join(folder, "interrupted.jsonl"), qpath)
        html = _history(lab)
        assert _bytes(*kept) == kept, "drawing History cleared the hold or moved the approval"
        assert "A deploy was cut off: its process ended" in html
        assert "Revert to golden: approved" in html

    def test_a_save_that_measured_the_device_and_changed_no_golden(self, lab):  # noqa: F811
        from modules.nsot import repo as R
        rc, _o, err = R.git(lab["repo"], "commit", "--allow-empty", "-q", "-m",
                            "golden: measured\n\nSource: save_all\nActor: alex@example.com\n"
                            "Devices-Measured: r3, r9\nIntent-Match: yes (2 of 2)")
        assert rc == 0, err
        head = R.git(lab["repo"], "rev-parse", "HEAD")[1]
        assert "Measured, saved config unchanged (save_all)" in _history(lab)
        assert R.git(lab["repo"], "rev-parse", "HEAD")[1] == head, "drawing History committed"


class TestPersistEndToEnd:
    def test_a_persist_confirmed_on_the_card_is_in_history(self, tmp_path, monkeypatch):
        """The operator's r2, in test_persist_screen's lab (its fixture's body, called here
        because its name is this module's other lab's): the card's confirm, the real recorder
        put back where that lab put a spy."""
        from tests.test_persist_screen import lab as persist_lab
        built = persist_lab.__wrapped__(tmp_path, monkeypatch)
        monkeypatch.setattr("modules.nsot.onboard._record_native_persist",
                            REAL_RECORD_NATIVE_PERSIST)
        c = built["client"]
        html = c.get("/v2/device/r2/persist").get_data(as_text=True)
        vals = json.loads(re.search(r"hx-vals='([^']*)'", html[html.index("op-confirm"):]).group(1))
        out = c.post("/v2/device/r2/persist/confirm", data=vals).get_data(as_text=True)
        assert "Persisted" in out
        hist = c.get("/v2/device/r2/history").get_data(as_text=True)
        assert "Persisted: the startup config carries the running credential" in hist
        assert "test-person@example.invalid" in hist and "via device page" in hist
        lines = re.findall(r'<summary class="hist-sum">(.*?)</summary>', hist, re.S)
        assert lines and not [l for l in lines if "rotat" in l.lower()], (
            "a save is never drawn as a rotation (C362)")
