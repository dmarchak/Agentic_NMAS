"""Needs attention (Stage 7.2): one row shape, one source contract, job health first.

NSOT_STAGE7_PLAN section 1a: one list, every source, each row the same shape
(what, device, since, cause, operands, the ONE action); a source that could
not be read is a row, never an absence; and an empty page says what it looked
at, with the time of each source. NSOT_PLAN 8.6: each row keeps an empty
triage slot for Stage 8.

The job-health fixtures are the shapes systemd and the journal return,
measured on the NMAS host (tests/test_job_health.py).
"""

import json
import os
import re

import pytest

from modules import attention as A
from modules import job_health as J
from tests.test_job_health import LOADED, NOW, _fail, _ok, _runner

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: The fake runner answers every declared job with one measured journal (clab-sync's, a real
#: capture), so any declared job reads it. The first is the one asserted; clab-sync itself
#: left the declared jobs with the lab (C663).
FIRST = J.JOBS[0]
U = FIRST["unit"]


def _health(journal, **rows):
    """job_health.health() over the measured systemd shapes, with every other
    family empty unless given."""
    kw = dict(images=[], settings=[], rotations=[], ztp=[], responder=[],
              startup=[], sessions=[], version=[], readers=[], updater=[], heal_runner=[])
    kw.update(rows)
    return lambda: J.health(NOW, _runner(LOADED, journal), **kw)


# ---------------------------------------------------------------------------
# The row and the source contract
# ---------------------------------------------------------------------------

class TestTheRowRefusesASilentPart:
    GOOD = dict(source="drift", kind="drifted", key="k", what="x is failing",
                cause="because y", action={"label": "do z"}, level="danger")

    def test_a_complete_row_carries_every_part_and_an_empty_triage_slot(self):
        r = A.row(**self.GOOD, devices=["r1", ""], since=NOW, operands={"a": 1})
        assert r["id"] == "drift:k" and r["devices"] == ["r1"]
        assert r["since"].endswith("Z") and r["triage"] is None
        assert r["action"] == {"known": True, "label": "do z"}

    @pytest.mark.parametrize("part", ["what", "cause", "key", "source"])
    def test_no_cause_or_no_what_is_refused(self, part):
        with pytest.raises(A.RowRefused, match=part):
            A.row(**{**self.GOOD, part: "  "})

    @pytest.mark.parametrize("action", [None, {}, {"label": ""}, "do z"])
    def test_no_action_is_refused(self, action):
        with pytest.raises(A.RowRefused, match="action"):
            A.row(**{**self.GOOD, "action": action})

    def test_an_unknown_level_is_refused(self):
        with pytest.raises(A.RowRefused, match="level"):
            A.row(**{**self.GOOD, "level": "green"})

    def test_since_not_recorded_stays_none(self):
        """None is drawn as 'not recorded', never replaced by now."""
        assert A.row(**self.GOOD)["since"] is None


class TestTheSourceContract:
    def test_an_unreadable_source_is_a_row_never_an_absence(self):
        res = A.source_result("x", "Thing", read_at=NOW, took_ms=3, error="it timed out")
        assert res["state"] == "unreadable" and len(res["rows"]) == 1
        r = res["rows"][0]
        assert r["level"] == "unknown" and "Thing could not be read" in r["what"]
        assert "not the same as nothing needing attention" in r["cause"]
        assert r["action"]["known"] is False

    def test_a_read_source_must_say_what_it_looked_at(self):
        with pytest.raises(A.RowRefused, match="looked at"):
            A.source_result("x", "Thing", read_at=NOW, took_ms=3, rows=[])

    def test_a_raising_adapter_is_still_a_row(self):
        def broken():
            raise KeyError("jobs")
        page = A.needs_attention([broken])
        assert page["headline"] == "1 thing(s) need attention"
        assert page["rows"][0]["level"] == "unknown" and page["unreadable"] == ["broken"]

    def test_a_source_past_its_promise_is_a_row_never_a_quiet_healthy_page(self):
        """C1271 (measured 2026-10-18): a source whose value was two hours past its 10-minute
        promise made no row on v2, and the sidebar read 0. CLAUDE.md: a stale source is
        itself a row, naming it, its value's age and its promise."""
        import time
        now = time.time()

        def stale():
            return A.source_result("job_health", "Job health", read_at=now, took_ms=1,
                                   checked="all fine", value_at=now - 7200,
                                   stale_after_seconds=600)

        def fresh():
            return A.source_result("drift", "Drift", read_at=now, took_ms=1,
                                   checked="all fine", value_at=now - 60,
                                   stale_after_seconds=600)
        page = A.needs_attention([stale, fresh])
        assert len(page["rows"]) == 1, "a source past its promise made no row"
        (r,) = page["rows"]
        assert r["level"] == "warning" and "Job health" in r["what"], r
        assert "2 h" in r["cause"] and "10 min" in r["cause"], r["cause"]
        assert page["badge"]["n"] == 1
        assert A.needs_attention([fresh])["rows"] == []                    # the control


# ---------------------------------------------------------------------------
# Source: job health
# ---------------------------------------------------------------------------

class TestJobHealthAsASource:
    def test_the_measured_failing_job_is_a_row_with_its_cause_and_since(self):
        journal = "\n".join([_ok(NOW - 73 * 1800)]
                            + [_fail(NOW - k * 1800) for k in range(72, 0, -1)])
        res = A.job_health_source(_health(journal))
        assert res["state"] == "read"
        rows = {r["id"]: r for r in res["rows"]}
        r = rows[f"job_health:{U}"]
        assert r["what"] == f"{U} is failing" and r["level"] == "danger"
        assert "nmas-clab-targets: command not found" in r["cause"]
        # SINCE is the streak's FIRST failure, not the latest one.
        assert r["since"] == A._iso(NOW - 72 * 1800)
        assert r["action"]["command"] == f"journalctl -u {U}.service -n 50 --no-pager"

    def test_ok_jobs_are_not_rows_and_are_counted_as_looked_at(self):
        res = A.job_health_source(_health(_ok(NOW - 60)))
        assert res["rows"] == []
        assert res["checked"] == f"{len(J.JOBS)} job-health row(s), {len(J.JOBS)} ok"
        assert res["detail"] == "read now"

    def test_a_stale_job_says_since_it_went_stale(self):
        res = A.job_health_source(_health(_ok(NOW - 4 * 3600)))
        r = {x["id"]: x for x in res["rows"]}[f"job_health:{U}"]
        assert r["what"] == f"{U} has not succeeded recently"
        assert r["since"] == A._iso(NOW - 4 * 3600 + FIRST["max_age_minutes"] * 60)

    def test_a_device_row_names_its_device_as_a_field(self):
        """Rows concerning a device carry it as a field, never parsed back out
        of the unit string (the adjacent-match family)."""
        from modules.nsot import credential_rotation as cr
        rot = J.rotation_rows([{"device": "r2", "state": cr.ROTATED_UNVERIFIED,
                                "failed_stage": "device_startup_config",
                                "at": "2026-09-28T10:00:00Z"}],
                              known=({"r2"}, ""))
        assert rot and rot[0]["device"] == "r2"
        res = A.job_health_source(_health(_ok(NOW - 60), rotations=rot))
        r = {x["id"]: x for x in res["rows"]}["job_health:rotation:r2"]
        assert r["devices"] == ["r2"] and r["level"] == "danger"
        assert "nmas-persist-native r2" in r["cause"]

    def test_departed_and_not_applicable_are_not_rows(self):
        gone = [{"unit": "rotation:r9", "device": "r9", "what": "x",
                 "state": "departed", "detail": "left", "max_age_minutes": 0}]
        na = [{"unit": "yang", "what": "x", "state": "not_applicable",
               "detail": "declared", "max_age_minutes": 0}]
        res = A.job_health_source(_health(_ok(NOW - 60), rotations=gone, settings=na))
        assert res["rows"] == []

    def test_an_unmapped_state_is_drawn_loud_with_its_own_name(self):
        new = [{"unit": "new-thing", "what": "x", "state": "exploded",
                "detail": "d", "max_age_minutes": 0}]
        res = A.job_health_source(_health(_ok(NOW - 60), version=new))
        r = res["rows"][0]
        assert r["level"] == "danger" and r["what"] == "new-thing reads exploded"

    def test_a_health_read_that_raises_is_the_unreadable_row(self):
        def boom():
            raise OSError("systemctl gone")
        res = A.job_health_source(boom)
        assert res["state"] == "unreadable"
        assert "systemctl gone" in res["rows"][0]["cause"]

    def _rows(self):
        """A REAL non-ok row from each family's own builder (C164): the action
        is asked of the row the code writes, never of a unit name."""
        from modules.nsot import credential_rotation as cr

        def systemd(show, journal=""):
            return lambda cmd: (0, show) if cmd[0] == "systemctl" else (0, journal)

        out = {}
        out["rotation"] = J.rotation_rows([{"device": "r2", "state": cr.ROTATED_UNVERIFIED,
                                            "failed_stage": "device_startup_config",
                                            "at": "2026-09-28T10:00:00Z"}], known=({"r2"}, ""))
        out["startup"] = J.startup_rows(read=lambda: {"at": 900.0, "devices": [
            {"list": "Default", "device": "s1", "state": "not_persisted", "detail": "old"}]},
            now=1000.0)
        out["settings"] = J.settings_rows(guards={"syslog_host": ["onboarding's syslog block"]},
                                          load=lambda: {})
        out["settings-contradiction"] = J.settings_rows(
            guards={"syslog_host": ["onboarding's syslog block"]},
            load=lambda: {"syslog_host": "h", "settings_not_applicable": {
                "syslog_host": {"by": "p", "at": "t", "reason": "r"}}})
        out["ztp-responder"] = J.ztp_responder_rows(
            run=systemd("LoadState=loaded\nActiveState=inactive\nListen=[::]:69\n"),
            # ZTP configured: with no fragment the builder rightly returns nothing.
            get=lambda k, d="": "/etc/kea/ztp.json" if k == "kea_ztp_fragment" else "")
        out["ssh"] = J.ssh_session_rows({"192.0.2.1": {
            "held": 4, "budget": 4, "lines": 5,
            "sessions": [{"owner": "pipeline", "age_s": 30, "idle_s": 30, "pooled": False}] * 4}})
        out["running-version"] = J.version_rows(loaded="a" * 40, checkout="b" * 40)
        return out

    #: Families whose rows cannot be built here without their own service
    #: faked end to end; each still carries an action in the builder, and this
    #: list may only shrink.
    NOT_DRIVEN = {"vm-images (a Proxmox client)", "ztp-posture (Kea)"}

    def test_every_non_ok_family_row_carries_its_own_action(self):
        rows = self._rows()
        assert len(rows) == 7, sorted(rows)   # the lab sync's owner rows left (C663)
        for fam, fam_rows in rows.items():
            bad = [r for r in fam_rows if r["state"] not in J.OK_STATES]
            assert bad, (fam, fam_rows)
            for r in bad:
                act = A._job_action(r)
                assert act.get("known", True) is True and act["label"], (fam, r)
        assert len(self.NOT_DRIVEN) == 2

    def test_a_named_command_is_the_command_the_detail_names(self):
        """The action repeats the remedy the detail already wrote, so the two
        cannot say different things."""
        rows = self._rows()
        r = rows["startup"][0]
        assert A._job_action(r)["command"] == "nmas-persist-native s1 --list Default"
        assert "nmas-persist-native s1 --list Default" in r["detail"]
        v = rows["running-version"][0]
        assert A._job_action(v)["command"] in v["detail"].replace("`", "")

    def test_a_failing_heartbeat_check_names_its_remedy(self):
        """C151: a device told to heartbeat with no rule fails the check within
        the hour; the row's action is regenerating the rules, not the journal."""
        job = next(j for j in J.JOBS if j["unit"] == "nmas-heartbeat-check")
        row = J.job_status(job, NOW, _runner(LOADED, "\n".join([_ok(NOW - 7200), _fail(NOW - 60)])))
        act = A._job_action(row)
        assert row["state"] == "failing" and act["href"] == "/v2/monitoring/heartbeat"
        assert "command" not in act, "the remedy is the page, never a command with a placeholder"
        ok_row = J.job_status(job, NOW, _runner(LOADED, _ok(NOW - 60)))
        assert "action" not in ok_row, "an ok job names no remedy"

    def test_an_unknown_state_names_no_remedy(self):
        def unreadable():
            raise ValueError("Expecting value")
        unknown = J.startup_rows(read=unreadable, now=1000.0)[0]
        assert unknown["state"] == "unknown"
        assert A._job_action(unknown)["known"] is False

# ---------------------------------------------------------------------------
# The page, the route and the list (v2's Needs attention; today's panel, nmas_attention.js,
# drew the same payload until it left with today's index at 7.8, 2026-10-17, P7-27)
# ---------------------------------------------------------------------------

def _panel(payload):
    """The list as v2 draws it (`templates/v2/_attention.html`, the payload masked as
    `routes.v2._attention` masks it), through the app's own Jinja."""
    import app as nmas
    from flask import render_template
    from modules.outbound import mask_payload

    with nmas.app.test_request_context("/v2/attention"):
        return render_template("v2/_attention.html", a=mask_payload(payload),
                               attention_trigger="")


def _system(payload):
    """The same list in Settings › System health's view (the UX fork's step 5a, C4452): its
    rows Mercury's own (`attention.about_mercury`), grouped alike as `routes.v2._attention`
    groups them, then What was checked, which left Home for that page."""
    import app as nmas
    from flask import render_template
    from modules.outbound import mask_payload
    from routes.v2 import _system_view

    p = mask_payload(payload)
    p = dict(p, mercury_count=len(p.get("mercury") or []),
             mercury=A.group_alike(p.get("mercury") or []))
    with nmas.app.test_request_context("/v2/system-health"):
        return render_template("v2/_attention.html", a=_system_view(p), view="system",
                               attention_trigger="")


def _checked(payload):
    """What was checked, as System health draws it."""
    html = _system(payload)
    return html[html.index("What was checked</h2>"):]


class TestThePageAndThePanel:
    def test_nothing_says_what_it_looked_at_and_when(self, monkeypatch):
        monkeypatch.setattr(A, "SOURCES", (lambda: A.job_health_source(_health(_ok(NOW - 60))),))
        page = A.needs_attention()
        assert page["headline"] == "Nothing needs attention" and page["rows"] == []
        src = page["sources"][0]
        assert src["state"] == "read" and src["read_at"] and src["checked"]
        html = _panel(page)
        # The evidence is one level down, one row per source (the operator's
        # presentation rule, 2026-09-28): the source and what it found. On the UX fork (C4452,
        # step 5a) that level is Settings › System health, Home linking to it.
        assert "<strong>Nothing needs attention</strong>" in html
        assert "Every source answered and none reports anything a person must do." in html
        assert "<td>Job health</td>" not in html and 'href="/v2/system-health' in html
        evidence = _checked(page)
        assert "<td>Job health</td>" in evidence and src["checked"] in evidence

    def test_rows_are_worst_first_and_drawn_with_every_part(self, monkeypatch):
        journal = "\n".join([_ok(NOW - 73 * 1800), _fail(NOW - 60)])
        unk = [{"unit": "running-version", "what": "x", "state": "unknown",
                "detail": "could not ask", "max_age_minutes": 0}]
        monkeypatch.setattr(A, "SOURCES", (lambda: A.job_health_source(
            _health(journal, version=unk)),))
        page = A.needs_attention()
        # Mercury's own jobs and its running version (the UX fork's step 5a, C4452): drawn by
        # the same list on Settings › System health, none on Home.
        assert page["rows"] == []
        levels = [r["level"] for r in page["mercury"]]
        # The fake runner answers every systemd unit with this journal, so
        # each is failing; the unknown row sorts after all of them.
        assert levels == ["danger"] * len(J.JOBS) + ["unknown"], levels
        html = _system(page)
        assert f"{U} is failing" in html and "command not found" in html
        # An age, with the absolute time in its `datetime` (answer first, detail below).
        assert f"journalctl -u {U}.service" in html
        assert re.search(r'since <time class="stamp" datetime="20', html), html
        # Board NA-R (2026-11-02): the level on the row's one line, in its severity's section.
        # The operator, 2026-11-03: "not recorded" read as missing data; a row whose source keeps
        # no start says that, in the corner and the meta line.
        assert '<span class="att-level">Unknown</span>' in html
        assert "start not tracked" in html and "its source does not track when it began" in html
        # Worst first, as drawn.
        assert html.index('<span class="att-level">Critical</span>') < \
            html.index('<span class="att-level">Unknown</span>')
        assert html.index("Critical · ") < html.index("Unknown · 1")

    def test_a_failed_read_is_never_drawn_as_nothing(self, monkeypatch):
        """On v2 the list is drawn on the server: a read that raises is the request's failure,
        answered in place as "Couldn't load" (the v2 swap rule), never an empty list. The read
        is of the value the background holds (`attention_store.read`, C3166)."""
        import app as nmas
        from modules import attention_store

        def boom(*_a, **_k):
            raise RuntimeError("timeout")
        monkeypatch.setattr(attention_store, "read", boom)
        kept = _decided()
        r = nmas.app.test_client().get("/v2/attention", headers={"HX-Request": "true"})
        assert _decided() == kept, "a failed read resolved or acknowledged nothing"
        body = r.get_data(as_text=True)
        assert r.status_code >= 500 and "timeout" in body
        assert "Nothing needs attention" not in body

    def test_every_value_is_escaped(self, monkeypatch):
        bad = [{"unit": "<img src=x>", "what": "x", "state": "unknown",
                "detail": "<script>alert(1)</script>", "max_age_minutes": 0}]
        monkeypatch.setattr(A, "SOURCES", (lambda: A.job_health_source(
            _health(_ok(NOW - 60), version=bad)),))
        html = _panel(A.needs_attention())
        assert "<script>alert" not in html and "<img src=x" not in html
        assert "&lt;script&gt;" in html

    def test_the_route_answers_the_page(self, monkeypatch):
        import app as nmas
        journal = "\n".join([_ok(NOW - 3600), _fail(NOW - 60)])
        monkeypatch.setattr(A, "SOURCES", (lambda: A.job_health_source(
            _health(journal)),))
        # A failing `nmas-*` job is Mercury's own (the UX fork's step 5a, C4452): Settings ›
        # System health's list answers it, Home's counts it in its one line.
        r = nmas.app.test_client().get("/v2/system-health/list")
        assert r.status_code == 200
        assert f"{U} is failing" in r.get_data(as_text=True)
        kept = _decided()
        home = nmas.app.test_client().get("/v2/attention").get_data(as_text=True)
        assert _decided() == kept, "drawing the list resolved or acknowledged nothing"
        assert f"{U} is failing" not in home and 'data-mercury-line="' in home

    def test_the_landing_view_includes_the_panel_and_loads_its_script(self, monkeypatch):
        """Needs attention is v2's landing (`/v2/`, and `/` answers 302 to it since P7-27): the
        list is drawn in it and re-fetched from its own route."""
        import app as nmas
        monkeypatch.setattr(A, "SOURCES", (lambda: A.job_health_source(_health(_ok(NOW - 60))),))
        kept = _decided()
        html = nmas.app.test_client().get("/v2/").get_data(as_text=True)
        assert _decided() == kept, "drawing the landing resolved or acknowledged nothing"
        assert 'id="attention"' in html and 'hx-get="/v2/attention' in html
        assert "Nothing needs attention" in html


# ---------------------------------------------------------------------------
# Source: drift, with coverage (C96)
# ---------------------------------------------------------------------------

from tests import payload_providers as P  # noqa: E402


def _status(**kw):
    base = {"list": "lab", "state": "idle", "disabled": False, "last_run": None,
            "last_ts": 0}
    base.update(kw)
    return lambda: base


class TestAGroupedAlertRowsTitle:
    """C2326 (blind session 6's R8, 2026-11-03: r7's two telemetry streams lost drew "2 alerts
    began together"): the title names where and what."""

    def test_r7_s_two_streams(self):
        members = [{"rule": f"NMAS telemetry stream lost: r7 subscription {s}", "device": "r7"}
                   for s in ("102", "101")]
        assert A.group_title(members) == "r7: 2 telemetry streams lost (101, 102)"

    def test_several_devices_and_rules(self):
        members = [{"rule": "Interface down", "device": "r2"},
                   {"rule": "IP SLA probe failing", "device": "r2"},
                   {"rule": "Device unreachable (SNMP)", "device": "r1"},
                   {"rule": "Interface down", "device": "r4"},
                   {"rule": "Interface down", "device": "s1"}]
        assert A.group_title(members) == (
            "4 devices (r1, r2, r4 and 1 more): 5 alerts: Device unreachable (SNMP), "
            "IP SLA probe failing, Interface down")

    def test_no_device_named(self):
        assert A.group_title([{"rule": "Interface down", "device": ""},
                              {"rule": "Interface down", "device": None}]) == \
            "2 alerts: Interface down"


class TestDriftAsASource:
    def test_the_row_counts_the_lines_that_differ_and_says_when_the_device_was_read(
            self, monkeypatch, tmp_path):
        """C2319 (blind session 6's R3: one added line read as "11 diff line(s)", and the row
        stood after the device was put back): through run_drift_check(), r2's row counts its
        diff's +/- lines, never its headers or context, and names when r2 itself was read."""
        import difflib

        from modules import drift_check as D
        golden = [f"line {i}" for i in range(12)]
        one_more = golden[:6] + [" ip ospf authentication"] + golden[6:]
        diff = list(difflib.unified_diff(golden, one_more, "golden", "running", lineterm=""))
        assert (len(diff), D.changed_lines(diff)) == (10, 1), diff

        P._drift_run(monkeypatch, tmp_path)
        res = A.drift_source()
        drifted = {r["id"].split(":", 2)[2]: r for r in res["rows"]}["drifted:r2"]
        import re
        got = re.search(r"by (\d+) changed line\(s\), read at \d{4}-\d\d-\d\dT", drifted["cause"])
        assert got, drifted["cause"]
        # C2807: the row's Details carry the same count its words say, never the diff's length.
        assert 0 < int(got.group(1)) == drifted["operands"]["changed_lines"], drifted["operands"]
        assert "diff_lines" not in drifted["operands"], drifted["operands"]
        assert "it stands until the next drift check reads the device again" in drifted["cause"]

    def test_a_run_recorded_before_says_its_diff_s_length_and_the_run_s_time(self):
        last = {"ok": True, "checked": 1, "inventory": 1,
                "drifted_devices": [{"hostname": "r2", "diff_lines": 11}]}
        res = A.drift_source(_status(last_run=last, last_ts=NOW - 600), now=NOW)
        r = next(x for x in res["rows"] if x["id"].endswith("drifted:r2"))
        assert "by 11 diff line(s), seen by the drift check at " in r["cause"], r["cause"]

    def test_a_real_run_gives_a_row_per_device_it_did_not_clear(self, monkeypatch, tmp_path):
        """Through run_drift_check(): r1 clean, r2 drifted, r3 no golden, r4
        unreachable. Every device but the clean one is a row, each naming it."""
        P._drift_run(monkeypatch, tmp_path)
        res = A.drift_source()
        rows = {r["id"].split(":", 2)[2]: r for r in res["rows"]}
        drifted = rows["drifted:r2"]
        assert drifted["level"] == "danger" and drifted["devices"] == ["r2"]
        assert drifted["operands"]["changed_lines"] > 0
        assert drifted["operands"]["coverage"] == "checked 2 of 4"
        # Both answers on the row (the operator's overnight list, item 7): Capture and Deploy.
        assert drifted["action"]["label"].startswith("Save the device's running config as its saved config")
        assert (drifted["action"]["open"], drifted["action"]["device"]) == ("drift", "r2")
        from flask import render_template
        import app as APP
        with APP.app.test_request_context("/v2/"):
            html = render_template("v2/_attention.html", a={
                "ok": True, "rows": [drifted], "sources": [], "headline": "1", "counts": {},
                "badge": {"n": 1, "level": "danger"}})
        lst = drifted["action"]["list"]
        assert f'href="/v2/device/r2?list={lst}&amp;op=capture">Save r2\'s running config…</a>' in html, html
        assert f'href="/v2/device/r2?list={lst}&amp;op=deploy">Deploy intent to r2…</a>' in html
        # The check saw drift at a time; since when it has differed is not
        # recorded, so since stays empty rather than claiming the run time.
        assert drifted["since"] is None and "not recorded" in drifted["cause"]
        assert rows["skipped:r3"]["action"]["label"].startswith("Save its running config")
        assert rows["unreachable:r4"]["level"] == "unknown"
        assert not any("r1" in r["devices"] for r in res["rows"])
        assert "checked 2 of 4" in res["checked"] and "manual" in res["checked"]

    def test_devices_outside_config_drift_are_its_finding_never_rows(self):
        """The operator, 2026-11-10 (the Lab 9 kit's "was not checked for drift" rows): a
        device the drift check can compare with nothing is said under What was checked, how
        many and why, each reason once; nothing is wrong, so there is no row."""
        golden = "Arista EOS (driver arista_eos): Mercury keeps a golden only for a platform"
        last = {"ok": True, "checked": 1, "inventory": 1, "drifted_devices": [], "skipped": [],
                "errors": [], "triggered_by": "scheduled", "excluded": [
                    {"hostname": "sw-b", "kind": "no_golden_platform", "reason": golden},
                    {"hostname": "ctl", "kind": "host", "reason": "a host: not in config drift"},
                    {"hostname": "sw-a", "kind": "no_golden_platform", "reason": golden}]}
        res = A.drift_source(_status(last_run=last, last_ts=NOW - 600), now=NOW)
        assert res["rows"] == [] and res["state"] == "read"
        assert ("checked 1 of 1, triggered by scheduled; 3 devices not in config drift, never "
                f"checked: sw-a, sw-b ({golden}); ctl (a host: not in config drift)") \
            in res["checked"], res["checked"]

    def test_a_large_fleets_excluded_devices_are_counted_not_listed(self):
        hosts = [{"hostname": f"h{i:03d}", "kind": "host",
                  "reason": "a host: not in config drift"} for i in range(900)]
        last = {"ok": True, "checked": 0, "inventory": 0, "drifted_devices": [], "skipped": [],
                "errors": [], "excluded": hosts}
        res = A.drift_source(_status(last_run=last, last_ts=NOW - 600), now=NOW)
        assert ("900 devices not in config drift, never checked: h000, h001, h002, h003, h004 "
                "and 895 more (a host: not in config drift)") in res["checked"]
        assert "h005" not in res["checked"] and res["rows"] == []

    def test_an_observe_only_device_with_no_golden_is_asked_for_a_capture_alone(self):
        """Save… also writes the startup configuration, which observe refuses: the row of an
        observe-only device names Capture and nothing Mercury would refuse."""
        last = {"ok": True, "checked": 0, "inventory": 2, "drifted_devices": [], "errors": [],
                "skipped": [{"hostname": "sw2960", "reason": "no saved config yet",
                             "observe": True},
                            {"hostname": "r1", "reason": "no saved config yet"}]}
        res = A.drift_source(_status(last_run=last, last_ts=NOW - 600), now=NOW)
        rows = {r["id"].split(":", 2)[2]: r for r in res["rows"]}
        observe = rows["skipped:sw2960"]["action"]["label"]
        assert observe == ("Save its running config from its device page (Save running config, beside its name): sw2960 is "
                           "observe-only, so the capture records what it holds as its saved config "
                           "and changes nothing on it")
        assert "Save…" not in observe and "Save…" in rows["skipped:r1"]["action"]["label"]
        assert rows["skipped:sw2960"]["level"] == rows["skipped:r1"]["level"] == "warning"

    def test_the_value_is_dated_by_the_run_not_by_the_read(self):
        last = {"ok": True, "inventory": 1, "checked": 1, "clean": 1,
                "drifted_devices": [], "skipped": [], "errors": [],
                "triggered_by": "scheduled"}
        res = A.drift_source(_status(last_run=last, last_ts=NOW - 600), now=NOW)
        assert res["value_at"] == A._iso(NOW - 600) and res["value_at"] != res["read_at"]
        assert res["rows"] == []

    def test_switched_off_is_a_row_naming_who_and_since(self):
        res = A.drift_source(_status(disabled=True, disabled_by="ops@example.com",
                                     disabled_at="2026-08-30T10:03:00Z"), now=NOW)
        r = res["rows"][0]
        assert r["what"] == "Drift checking is switched off for lab"
        assert "ops@example.com" in r["cause"] and r["since"] == "2026-08-30T10:03:00Z"

    def test_never_run_is_unknown_not_clean(self):
        res = A.drift_source(_status(), now=NOW)
        assert [r["level"] for r in res["rows"]] == ["unknown"]
        assert "unknown" in res["rows"][0]["cause"]

    def test_a_failed_run_is_a_row_with_its_reason(self):
        res = A.drift_source(_status(last_run={"ok": False, "summary": "Drift check failed: boom"},
                                     last_ts=NOW - 60), now=NOW)
        assert res["rows"][0]["cause"] == "Drift check failed: boom"

    def test_an_old_run_is_a_row_and_its_findings_still_stand(self):
        from modules import drift_check as D
        last = {"ok": True, "inventory": 2, "checked": 2, "drifted_devices":
                [{"hostname": "r2", "diff_lines": 4}], "skipped": [], "errors": []}
        old = NOW - (A.DRIFT_STALE_INTERVALS + 1) * D._get_interval()
        res = A.drift_source(_status(last_run=last, last_ts=old), now=NOW)
        keys = [r["id"] for r in res["rows"]]
        assert keys == ["drift:lab:stale", "drift:lab:drifted:r2"]

    def test_a_row_about_the_checker_opens_where_it_is_acted_on(self):
        """Switched off, never run, failed, old, a device not checked or not reached: each
        names Settings › Installation › Diagnostics and links it, where Check now and the
        switch are (today's Drift tab, which these rows named with no link, left at 7.8 on
        2026-10-15; C96's "what the run found" is the real-run test above, on this page)."""
        import app as APP

        last = {"ok": True, "inventory": 3, "checked": 1, "clean": 1, "drifted_devices": [],
                "skipped": [{"hostname": "r2", "reason": "the golden is refused"}],
                "errors": [{"hostname": "r3", "reason": "timed out"}]}
        sources = (A.drift_source(_status(disabled=True), now=NOW),
                   A.drift_source(_status(last_run={"ok": False, "summary": "boom"},
                                          last_ts=NOW - 60), now=NOW),
                   A.drift_source(_status(last_run=last, last_ts=NOW - 10 ** 7), now=NOW))
        rows = {r["kind"]: r for s in sources for r in s["rows"]}
        assert set(rows) == {"disabled", "never", "failed", "stale", "skipped", "unreachable"}
        for kind, r in rows.items():
            assert r["action"].get("href") == "/v2/settings/installation?tab=diagnostics", kind
            assert "Settings › Installation › Diagnostics" in r["action"]["label"], kind
            assert "Drift panel" not in r["action"]["label"], kind
        page = APP.app.test_client().get(rows["never"]["action"]["href"])
        assert page.status_code == 200 and 'id="diag-drift"' in page.get_data(as_text=True)


# ---------------------------------------------------------------------------
# Source: the approval queue, and the attach rule
# ---------------------------------------------------------------------------

def _drift_status_with(host):
    last = {"ok": True, "inventory": 2, "checked": 2, "clean": 1,
            "drifted_devices": [{"hostname": host, "diff_lines": 6}],
            "skipped": [], "errors": [], "triggered_by": "scheduled"}
    return _status(list="lab", last_run=last, last_ts=NOW - 60)


def _item(host, kind="update_golden_config", **kw):
    return {"id": f"q-{host}-{kind}", "status": "pending", "action_type": kind,
            "device_hostname": host, "description": f"Config drift detected on {host}",
            "context": "Detected by scheduled drift check", "created_ts": NOW - 50, **kw}


class TestApprovalsAsASource:
    @pytest.fixture
    def queue(self, tmp_path, monkeypatch):
        from modules import approval_queue as Q
        path = tmp_path / "approval_queue.json"
        monkeypatch.setattr(Q, "_queue_path", lambda list_name="": str(path))
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        return Q, path

    def test_the_read_writes_nothing_and_applies_expiry_in_memory(self, queue):
        import time as _time
        Q, path = queue
        # The reader expires against the WALL clock, so these are real times.
        fresh = _item("r2", created_ts=_time.time() - 60)
        old = _item("r9", created_ts=_time.time() - (Q.EXPIRY_HOURS + 1) * 3600)
        path.write_text(json.dumps([fresh, old]))
        before = path.read_bytes()
        pending, reason = Q.read_pending()
        assert reason is None and [e["device_hostname"] for e in pending] == ["r2"]
        assert path.read_bytes() == before, "a read changed the queue"

    def test_an_unreadable_queue_is_its_own_answer_not_empty(self, queue):
        Q, path = queue
        path.write_text('[{"id": "q1", "status": "pen')                 # torn
        res = A.approvals_source()
        assert res["state"] == "unreadable" and "could not be read" in res["rows"][0]["cause"]

    def test_absent_is_nothing_waiting(self, queue):
        res = A.approvals_source()
        assert res["state"] == "read" and res["rows"] == []
        assert res["checked"] == "list lab: 0 pending approval(s)"

    def test_a_drift_item_folds_into_its_drift_row(self, queue):
        page = A.needs_attention([lambda: A.drift_source(_drift_status_with("r2"), now=NOW),
                                  lambda: A.approvals_source(lambda: ([_item("r2")], None))])
        assert len(page["rows"]) == 1, [r["id"] for r in page["rows"]]
        r = page["rows"][0]
        assert r["id"] == "drift:lab:drifted:r2" and len(r["attached"]) == 1
        assert r["attached"][0]["source"] == "approvals"
        assert r["action"]["label"].startswith("Save r2's running config as its saved config from its History tab")
        assert r["action"]["href"] == "/v2/device/r2?tab=history"
        assert "1 thing(s)" in page["headline"]
        html = _panel(page)
        assert "Also: An approval is waiting" in html

    def test_a_drift_item_whose_drift_is_gone_stands_alone_and_says_so(self, queue):
        page = A.needs_attention([lambda: A.drift_source(_drift_status_with("r3"), now=NOW),
                                  lambda: A.approvals_source(lambda: ([_item("r2")], None))])
        ids = sorted(r["id"] for r in page["rows"])
        assert ids == ["approvals:q-r2-update_golden_config", "drift:lab:drifted:r3"]
        alone = next(r for r in page["rows"] if r["id"].startswith("approvals:"))
        assert alone["attach_to"], alone
        # Today's panel said "It is about …, which is not on this page" beside it until it left
        # with today's index at 7.8 (P7-27); v2's list does not draw `attach_to` (the register
        # row named in the P7-27 commit), and draws the row's own words.
        assert "An approval is waiting: Config drift detected on r2" in _panel(page)

    def test_any_other_approval_is_its_own_row(self, queue):
        res = A.approvals_source(lambda: ([_item("r2", kind="revert_to_golden")], None))
        r = res["rows"][0]
        assert r["attach_to"] is None and r["devices"] == ["r2"]
        assert r["since"] == A._iso(NOW - 50)

    def test_the_route_masks_what_a_row_quotes(self, queue, monkeypatch):
        import app as nmas
        secret = _item("r2", kind="revert_to_golden",
                       description="snmp-server community Pl4ntedC0mmunity RO")
        monkeypatch.setattr(A, "SOURCES", (lambda: A.approvals_source(
            lambda: ([secret], None)),))
        kept = _decided()
        body = nmas.app.test_client().get("/v2/attention").get_data(as_text=True)
        assert _decided() == kept, "drawing the row resolved or acknowledged nothing"
        assert "Pl4ntedC0mmunity" not in body and "redacted" in body


def _decided():
    """What drawing Needs attention must leave as it was: every acknowledgement, withdrawn and
    expired ones included (`acknowledgements.read(every=True)`), and every pending approval
    of the network drawn (`approval_queue.read_pending`): a row drawn is never acknowledged or
    resolved."""
    from modules import acknowledgements, approval_queue, config
    return (acknowledgements.read(every=True),
            approval_queue.read_pending(config.get_current_list_name()))


# ---------------------------------------------------------------------------
# Source: pending onboardings
# ---------------------------------------------------------------------------

def _pending(name, state, **kw):
    return {"identity": f"uid:{name}", "name": name, "state": state,
            "onboarded_at": "2026-09-27T10:00:00Z", "age_seconds": 30 * 3600,
            "address_source": "static", "credential_findable": True, **kw}


class TestPendingOnboardingsAsASource:
    def test_in_flight_is_counted_not_listed(self, monkeypatch):
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        res = A.pending_onboarding_source(lambda: [_pending("bp-a", "in_flight")])
        assert res["rows"] == [] and res["checked"] == "list lab: 1 pending, 1 within their first day"

    def test_overdue_is_a_row_with_its_action(self, monkeypatch):
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        res = A.pending_onboarding_source(lambda: [_pending("bp-a", "overdue")])
        r = res["rows"][0]
        assert r["what"] == "bp-a was onboarded 30 h ago and has never been reached"
        assert r["since"] == "2026-09-27T10:00:00Z" and "Verify" in r["action"]["label"]

    def test_a_credential_nothing_can_find_is_danger_even_in_flight(self, monkeypatch):
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        res = A.pending_onboarding_source(
            lambda: [_pending("bp-b", "in_flight", credential_findable=False)])
        r = res["rows"][0]
        assert r["level"] == "danger" and "Abandon" in r["action"]["label"]
        assert "0 within their first day" in res["checked"]

    def test_a_credential_nothing_can_find_is_headed_in_70_alone_or_grouped(self, monkeypatch):
        """C3543: two such devices grouped were headed "Each of 2 devices cannot be verified:
        its staged credential cannot be found", 75 characters on the walk."""
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")
        res = A.pending_onboarding_source(
            lambda: [_pending("bp-b", "in_flight", credential_findable=False)])
        r = res["rows"][0]
        assert r["what"] == "bp-b cannot be verified: its staged credential is missing"
        grouped = A._alike_title(r["what"].replace("bp-b", A._SUBJECT, 1), 2, "devices")
        assert grouped == "Each of 2 devices cannot be verified: its staged credential is missing"
        assert len(grouped) <= 70

    def test_each_row_opens_the_pending_devices_page_not_todays_banner(self, monkeypatch):
        """Verify… and Abandon… are the pending device's page's (v2); today's pending banner,
        which the rows named with no link, left at 7.8 (2026-10-17, P7-25)."""
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "W4 walk")
        res = A.pending_onboarding_source(
            lambda: [_pending("bp-a", "overdue"),
                     _pending("bp-b", "in_flight", credential_findable=False)])
        assert len(res["rows"]) == 2
        for r in res["rows"]:
            name = r["devices"][0]
            assert "banner" not in r["action"]["label"], r["action"]
            assert "page" in r["action"]["label"], r["action"]
            assert r["action"]["href"] == f"/v2/device/{name}?list=W4%20walk", r["action"]

    def test_a_manifest_that_raises_is_the_unreadable_row(self, monkeypatch):
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "lab")

        def boom():
            raise ValueError("manifest damaged")
        res = A.pending_onboarding_source(boom)
        assert res["state"] == "unreadable" and "manifest damaged" in res["rows"][0]["cause"]


# ---------------------------------------------------------------------------
# Source: rollback blocks, through the ONE classifier and a REAL plan
# ---------------------------------------------------------------------------

class TestRollbackBlocksAsASource:
    @pytest.fixture
    def blocked(self, monkeypatch, tmp_path):
        """test_rollback_block_enforced's lab: r2's real config and committed
        intent, a block planted with the real record_rolled_back() on the
        program the real plan computes."""
        from tests.test_rollback_block_enforced import _plant, _program, _set_description
        from tests.test_capture import build_capture_lab

        lab = build_capture_lab(monkeypatch, tmp_path)
        _set_description(lab["repo"], "GigabitEthernet2", "C118-FAILED-CHANGE")
        _artifact, failed = _program(lab["repo"])
        _plant(lab["repo"], failed)
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        return lab

    def test_a_standing_block_is_a_row_naming_the_device(self, blocked):
        res = A.rollback_source()
        assert [r["id"] for r in res["rows"]] == ["rollback:Lab:r2"], res
        r = res["rows"][0]
        assert r["level"] == "warning" and r["devices"] == ["r2"]
        assert "C118 measurement" in r["cause"] and r["since"]
        # C544: both ways out, each its card on the v2 device page, never "no screen yet".
        assert r["action"]["known"] is True and "no screen" not in r["action"]["label"]
        assert {k: r["action"][k] for k in ("open", "device", "list")} == {
            "open": "revert_retry", "device": "r2", "list": "Lab"}
        assert "Revert intent…" in r["action"]["label"]
        assert "Retry with a reason…" in r["action"]["label"]
        assert res["checked"] == "list Lab: 1 standing, 0 no longer blocking"

    def test_a_block_whose_change_is_gone_is_counted_not_listed(self, blocked):
        from tests.test_rollback_block_enforced import _set_description
        _set_description(blocked["repo"], "GigabitEthernet2", "something else entirely")
        res = A.rollback_source()
        assert res["rows"] == []
        assert res["checked"] == "list Lab: 0 standing, 1 no longer blocking"

    def test_an_unreadable_record_is_ONE_row_and_plans_nothing(self, blocked, monkeypatch):
        """C158: the record blocks every plan; asked per device it would plan
        the whole fleet to say one thing."""
        import routes.deploy as rd
        path = os.path.join(blocked["repo"], ".nsot", "rolled_back.json")
        with open(path, "w") as fh:
            fh.write('{"r2": {"commands": [" shut')                  # torn
        monkeypatch.setattr(rd, "_artifact_for", lambda *a: pytest.fail("planned a device"))
        res = A.rollback_source()
        assert [r["id"] for r in res["rows"]] == ["rollback:Lab:record"]
        assert res["rows"][0]["level"] == "danger"
        assert "could not be read" in res["rows"][0]["cause"]


# ---------------------------------------------------------------------------
# Source: deploys and restores, from the REAL receipts a real apply writes
# ---------------------------------------------------------------------------

class TestDeploysAsASource:
    def test_a_real_apply_s4_clean_s3_refused(self, monkeypatch):
        """payload_providers.deploy_apply: s4 deploys and verifies, s3 is
        refused (its program moved since it was confirmed). The receipts it
        writes are the input: s4 is clean and absent, s3 is a warning, since
        nothing was sent to it."""
        P.deploy_apply(monkeypatch)
        res = A.deploy_source()
        assert res["state"] == "read", res
        by_dev = {r["devices"][0]: r for r in res["rows"]}
        assert sorted(by_dev) == ["s3"], [r["id"] for r in res["rows"]]
        r = by_dev["s3"]
        assert r["level"] == "warning" and r["operands"]["sent_lines"] == 0
        assert r["what"].startswith("The last deploy to s3: refused")
        # A refusal reads its receipt and plans again, on the v2 device page's History tab
        # (v2 has no Changes tab), and offers no Persist: nothing was sent.
        assert "History tab" in r["action"]["label"] and "open" not in r["action"]
        assert r["action"]["href"] == "/v2/device/s3?tab=history"
        assert "1 clean" in res["checked"] and "2 device(s)" in res["checked"]

    def _row(self, host, outcome, sent, at, **kw):
        return {"device": host, "outcome": outcome, "sent": sent, "at": at,
                "action": "deploy", "program_lines": 3 if sent else 0,
                "matches_confirmed": True if sent else None, "actor": "ops@example.com",
                "checks": {"ran": bool(sent), "ok": True if outcome == "deployed" else False,
                           "issues": kw.pop("issues", [])}, **kw}

    def test_a_later_clean_run_supersedes_a_failure(self):
        rows = [self._row("r2", "deployed", True, "2026-09-28T12:00:00Z"),       # newest
                self._row("r2", "failed", True, "2026-09-28T11:00:00Z")]
        res = A.deploy_source(lambda: {"state": "ok", "rows": rows})
        assert res["rows"] == []

    def test_a_failure_that_sent_is_danger_with_its_findings(self):
        # C1203: its rollback did not restore the device (a restored one is a Warning, below).
        rows = [self._row("r2", "failed", True, "2026-09-28T11:00:00Z", stage="verify",
                          reason="verify failed", issues=["ospf: 5 -> 3 neighbours"],
                          rollback={"performed": True, "state": "incomplete"})]
        r = A.deploy_source(lambda: {"state": "ok", "rows": rows})["rows"][0]
        assert r["level"] == "danger" and r["since"] == "2026-09-28T11:00:00Z"
        assert "ospf: 5 -> 3 neighbours" in r["cause"] and "rollback: incomplete" in r["cause"]

    def test_c1203_a_failure_rolled_back_to_as_it_was_is_one_warning(self):
        """C1203 (the operator, W4): one rollback that restored the device raised a Critical
        "last deploy failed" though nothing on the device was wrong after it. Restored (or
        nothing to undo) is one Warning row, still naming what failed; a program that was not
        the one confirmed stays Critical however it rolled back."""
        def level(**kw):
            rows = [self._row("r2", "failed", True, "2026-09-28T11:00:00Z", stage="verify",
                              reason="verify failed", issues=["ospf: 5 -> 3 neighbours"], **kw)]
            (r,) = A.deploy_source(lambda: {"state": "ok", "rows": rows})["rows"]
            return r["level"], r["cause"]

        for state in ("restored", "nothing_to_undo"):
            got, cause = level(rollback={"performed": True, "state": state})
            assert got == "warning" and f"rollback: {state}" in cause, (state, got)
        assert level(rollback={"performed": True, "state": "failed"})[0] == "danger"
        assert level(rollback={"performed": False})[0] == "danger"
        assert level(rollback={"performed": True, "state": "restored"},
                     matches_confirmed=False)[0] == "danger"

    #: Verify's words on R6's real receipt (Lab 8 step 6, 2026-10-20): RIP and RIPng declared by
    #: intent, with no neighbour until R7 existed.
    UNMET = ["rip is declared by intent and is not up after the change (no RIP neighbour); it "
             "was not up before it either",
             "ripng is declared by intent and is not up after the change (no RIPng neighbour); "
             "it was not up before it either"]

    def _landed_unmet(self, **kw):
        row = self._row("r6", "deployed", True, "2026-10-20T18:49:00Z",
                        saved_startup={"state": "saved"}, **kw)
        row["checks"].update(ok=False, intent_unmet=list(self.UNMET))
        return row

    def _adjacency(self, states, at):
        lst = A._page_network()
        return {"state": "ok", "doc": {"last_good": {
            "value": {"states": {f"{lst}:r6": states}}, "value_at": at}}}

    def test_a_deploy_whose_only_fault_is_an_unmet_protocol_says_so_and_how_it_clears(self):
        """C1450 (the operator, Lab 8 step 6): R6's deploy landed, read back and saved, with RIP
        and RIPng unmet only for want of R7. The row names what is unmet and that it clears when
        the adjacency forms, never "done … plan again"."""
        res = A.deploy_source(lambda: {"state": "ok", "rows": [self._landed_unmet()]},
                              adjacency={"state": "absent", "doc": None, "why": "none yet"})
        (r,) = res["rows"]
        assert r["kind"] == "unmet" and r["level"] == "warning"
        assert r["what"] == ("The last deploy to r6 landed, and RIP, RIPng declared by its "
                             "intent was not up after it")
        assert "RIP not read; RIPng not read" in r["cause"]
        assert r["action"]["label"].startswith("Build or check r6's RIP, RIPng peer: this "
                                               "clears when the adjacency reader sees it up")

    def test_it_clears_when_the_adjacency_reader_sees_each_up_after_the_deploy(self):
        rows = [self._landed_unmet()]
        up_after = self._adjacency({"rip": "up", "ripng": "up"}, "2026-10-21T03:00:00Z")
        res = A.deploy_source(lambda: {"state": "ok", "rows": rows}, adjacency=up_after)
        assert res["rows"] == []
        assert "1 with a protocol unmet after the deploy and up since" in res["checked"]
        # A read from before the deploy, or one protocol still down, keeps it.
        before = self._adjacency({"rip": "up", "ripng": "up"}, "2026-10-20T18:00:00Z")
        assert A.deploy_source(lambda: {"state": "ok", "rows": rows}, adjacency=before)["rows"]
        half = self._adjacency({"rip": "up", "ripng": "down"}, "2026-10-21T03:00:00Z")
        (r,) = A.deploy_source(lambda: {"state": "ok", "rows": rows}, adjacency=half)["rows"]
        assert "RIP up; RIPng down" in r["cause"]

    def test_an_unmet_protocol_beside_another_fault_stays_a_failed_row(self):
        row = self._landed_unmet(issues=["ospf: 5 -> 3 neighbours"])
        row["checks"]["issues"] = ["ospf: 5 -> 3 neighbours"]
        (r,) = A.deploy_source(lambda: {"state": "ok", "rows": [row]},
                               adjacency=self._adjacency({"rip": "up", "ripng": "up"},
                                                         "2026-10-21T03:00:00Z"))["rows"]
        assert r["kind"] == "failed" and "ospf: 5 -> 3 neighbours" in r["cause"]

    def test_unreadable_receipts_are_the_unreadable_row_and_absent_is_none(self):
        bad = A.deploy_source(lambda: {"state": "unreadable", "error": "line 3 is not JSON"})
        assert bad["state"] == "unreadable" and "line 3 is not JSON" in bad["rows"][0]["cause"]
        none = A.deploy_source(lambda: {"state": "absent", "rows": []})
        assert none["rows"] == [] and "no deploy or restore recorded" in none["checked"]


# ---------------------------------------------------------------------------
# Source: the last baseline decision, recorded IN the commit it judged
# ---------------------------------------------------------------------------

from tests.test_intent_match import _broken, lab  # noqa: E402,F401  (the fixture)


def _message(repo):
    import subprocess
    return subprocess.run(["git", "-C", repo, "log", "-1", "--format=%B"],
                          capture_output=True, text=True).stdout


def _save(config, **kw):
    from modules.nsot.repo import GoldenItem, save_golden
    return save_golden("Lab", [GoldenItem("r2", config, "203.0.113.12")],
                       actor="t", **{"source": "save_all", "inventory_size": 1, **kw})


class TestTheBaselineDecisionIsDurable:
    def test_a_denial_is_recorded_in_the_commit_with_its_reasons(self, lab):
        repo, captured = lab
        out = _save(_broken(captured))
        assert out["ok"] and not out["baseline"]
        msg = _message(repo)
        assert "Baseline: denied: " in msg and "r2 does not match its committed intent" in msg

    def test_an_earned_baseline_is_recorded_too(self, lab):
        repo, captured = lab
        out = _save(captured)
        assert out["baseline"].startswith("baseline/")
        assert "Baseline: earned" in _message(repo)

    def test_a_save_that_never_claimed_the_network_records_no_decision(self, lab):
        """A single-device capture passes baseline=False with no reasons: it
        did not ask, so there is no decision to record."""
        repo, captured = lab
        _save(_broken(captured), source="capture", baseline=False)
        assert "Baseline:" not in _message(repo)

    def test_a_caller_that_decided_records_its_own_reasons(self, lab):
        """Deploy and restore measure coverage themselves and pass
        baseline=False: their reasons lived only in their report."""
        repo, captured = lab
        _save(_broken(captured), source="pipeline", baseline=False,
              baseline_reasons=["the batch targeted 1 of 9 inventory devices"])
        assert "Baseline: denied: the batch targeted 1 of 9 inventory devices" in _message(repo)


class TestBaselineAsASource:
    @pytest.fixture(autouse=True)
    def _list(self, monkeypatch):
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")

    def test_a_denial_is_a_row_with_its_reasons_and_its_time(self, lab):
        repo, captured = lab
        _save(_broken(captured))
        res = A.baseline_source()
        [r] = res["rows"]
        assert r["level"] == "warning" and "save_all" in r["what"]
        assert "r2 does not match its committed intent" in r["cause"]
        assert r["since"] and res["value_at"] == r["since"]
        assert "Save all configs" in r["action"]["label"]
        # Whose decision it is: a Save All that changed nothing decides with
        # no commit to carry it, so the row names the decision's own commit.
        assert f"decided by commit {r['operands']['commit']}" in r["cause"]

    def test_a_later_earned_baseline_supersedes_it(self, lab):
        repo, captured = lab
        _save(_broken(captured))
        _save(captured)
        res = A.baseline_source()
        assert res["rows"] == [] and ": earned;" in res["checked"]

    def test_a_later_capture_that_never_asked_does_not_hide_it(self, lab):
        """The NEWEST DECISION decides, not the newest commit: a one-device
        capture after a denial made no decision and must not clear it."""
        repo, captured = lab
        _save(_broken(captured))
        _save(captured, source="capture", baseline=False)
        assert len(A.baseline_source()["rows"]) == 1

    def test_no_decision_recorded_says_so_and_a_failed_read_is_a_row(self, lab):
        none = A.baseline_source(lambda: "")
        assert none["rows"] == [] and "no fleet snapshot decision recorded yet" in none["checked"]

        def boom():
            raise RuntimeError("git log failed: not a repository")
        bad = A.baseline_source(boom)
        assert bad["state"] == "unreadable" and "not a repository" in bad["rows"][0]["cause"]


# ---------------------------------------------------------------------------
# Source: a line authorised again and again (C140 (1)), from REAL receipt rows
# ---------------------------------------------------------------------------

class TestRepeatedAuthorisationsAsASource:
    @pytest.fixture
    def store(self, monkeypatch):
        from modules.nsot import receipts
        monkeypatch.setattr("modules.config.get_current_list_name", lambda: "Lab")
        path = receipts.path_for("Lab")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        return path

    def _write(self, path, rows):
        with open(path, "w") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in rows))

    def _row(self, at, device, reason, sent=True, outcome="deployed"):
        return {"at": at, "device": device, "actor": "p@example.invalid", "sent": sent,
                "outcome": outcome, "authorised": [{"line": " shutdown", "reason": reason}]}

    def test_the_third_authorisation_of_one_line_on_one_device_is_a_row(self, store):
        self._write(store, [
            self._row("2026-09-20T10:00:00Z", "s4", "port unused this week"),
            self._row("2026-09-22T10:00:00Z", "s4", "port unused again today"),
            self._row("2026-09-23T10:00:00Z", "s4", "refused, not counted", sent=False,
                      outcome="refused"),
            self._row("2026-09-25T10:00:00Z", "s4", "still the same port"),
            self._row("2026-09-26T10:00:00Z", "s3", "a one-off on s3 only")])
        res = A.authorisation_source()
        [r] = res["rows"]
        assert r["devices"] == ["s4"] and r["operands"]["count"] == 3
        assert r["since"] == "2026-09-20T10:00:00Z" and "still the same port" in r["cause"]
        # The History tab (C908): no page has had a Changes tab since today's device page left.
        assert r["level"] == "warning" and "History tab" in r["action"]["label"]
        assert "2 device(s)" in res["checked"]

    def test_twice_is_not_a_pattern(self, store):
        self._write(store, [self._row("2026-09-20T10:00:00Z", "s4", "retry after a failure"),
                            self._row("2026-09-20T10:05:00Z", "s4", "retry after a failure")])
        assert A.authorisation_source()["rows"] == []

    def test_unreadable_receipts_are_a_row_and_none_recorded_says_so(self, store):
        with open(store, "w") as fh:
            fh.write("{not json\n")
        bad = A.authorisation_source()
        assert bad["state"] == "unreadable"
        os.remove(store)
        assert "no deploy or restore recorded" in A.authorisation_source()["checked"]


# ---------------------------------------------------------------------------
# 7.2 step 11: job health is read from its READER's store, never from systemd
# (it was 9.8 s of a 10 s landing page), and the readers' own liveness is
# judged at request time, never taken from the cached value.
# ---------------------------------------------------------------------------

from modules import config as _config  # noqa: E402
from modules import reader_job as _R  # noqa: E402
from modules.readers import job_health_reader as _JHR  # noqa: E402


class TestJobHealthFromTheReader:
    @pytest.fixture(autouse=True)
    def store(self, tmp_path, monkeypatch):
        monkeypatch.setattr(_config, "DATA_DIR", str(tmp_path))

    def _stored(self, monkeypatch, jobs, clock):
        monkeypatch.setattr(J, "health", lambda **kw: {"ok": True, "jobs": jobs})
        return _R.run_once(_JHR.READER, clock=clock)

    def test_the_reader_is_declared_and_says_what_its_interval_rests_on(self):
        assert _JHR.READER in _R.readers()
        assert "modules.readers.job_health_reader" in _R.DECLARED_MODULES
        assert "9.8 s" in _JHR.READER.interval_basis

    def test_its_read_leaves_out_every_readers_own_row(self, monkeypatch):
        seen = {}
        monkeypatch.setattr(J, "health", lambda **kw: seen.update(kw) or {"jobs": []})
        _JHR.read()
        assert seen == {"readers": []}

    def test_no_stored_value_is_an_unknown_row_never_nothing(self):
        res = A.job_health_source(readers_now=[])
        assert res["state"] == "unreadable"
        (r,) = res["rows"]
        assert r["level"] == "unknown" and "not read yet" in r["cause"]

    def test_a_reader_that_never_succeeded_names_its_last_error(self, monkeypatch):
        def boom(**kw):
            raise RuntimeError("systemctl refused")
        monkeypatch.setattr(J, "health", boom)
        _R.run_once(_JHR.READER, clock=lambda: NOW)
        res = A.job_health_source(readers_now=[])
        assert res["state"] == "unreadable" and "systemctl refused" in res["rows"][0]["cause"]

    def test_the_stored_rows_are_drawn_dated_by_the_value(self, monkeypatch):
        failing = {"unit": "clab-sync", "what": "x", "state": "failing", "detail": "it failed",
                   "since": NOW - 600}
        self._stored(monkeypatch, [failing, {"unit": "b", "state": "ok"}], lambda: NOW - 120)
        res = A.job_health_source(readers_now=[])
        assert res["state"] == "read" and res["value_at"] == A._iso(NOW - 120)
        assert [r["id"] for r in res["rows"]] == ["job_health:clab-sync"]
        assert res["detail"].startswith("stored by the reader")   # debug, one level down

    def test_a_stopped_reader_is_stale_although_its_cached_row_said_ok(self, monkeypatch):
        """The self-referential case: the cached value carries a
        reader:job-health row reading ok, from the moment it was written.
        The page must judge the reader NOW, from its store, and find it
        stopped."""
        frozen_self = {"unit": "reader:job-health", "what": "x", "state": "ok"}
        self._stored(monkeypatch, [frozen_self], lambda: NOW - 3600)
        live = _R.health_rows(now=NOW, population=[_JHR.READER])
        res = A.job_health_source(readers_now=live)
        rows = {r["id"]: r for r in res["rows"]}
        assert rows["job_health:reader:job-health"]["what"].endswith("has not succeeded recently")
        assert len([r for r in res["rows"] if r["id"] == "job_health:reader:job-health"]) == 1

    def test_a_reader_row_frozen_in_the_cache_is_never_drawn(self, monkeypatch):
        """The filter's own case: a reader row cached as failing, while that
        reader is fine NOW, must not appear (a problem already fixed, drawn
        from a value written before the fix)."""
        frozen = {"unit": "reader:job-health", "what": "x", "state": "failing",
                  "detail": "an old failure", "since": NOW - 900}
        self._stored(monkeypatch, [frozen], lambda: NOW - 30)
        live = _R.health_rows(now=NOW, population=[_JHR.READER])
        assert [x["state"] for x in live] == ["ok"]
        res = A.job_health_source(readers_now=live)
        assert res["rows"] == [], res["rows"]


class TestTheHealthyPageIsOneLine:
    """The operator's (a), with (c)'s forcing (2026-09-28): nothing needs
    attention is ONE line that still makes the positive claim, and any
    source that did not answer is a row. On v2's list (today's panel, which also judged a
    stored value's age on the page's own clock and made the row for a source that made none,
    until it left with today's index at 7.8, P7-27; v2 judges on the server: the register row
    named in the P7-27 commit)."""

    def _page(self, monkeypatch, *extra):
        live = lambda: A.job_health_source(_health(_ok(NOW - 60)))  # noqa: E731
        monkeypatch.setattr(A, "SOURCES", (live,) + extra)
        return A.needs_attention()

    def test_c3420_the_oldest_is_said_even_when_every_source_was_read_together(
            self, monkeypatch):
        """C3420: the summary dropped "the oldest <age>" when a press freshened the oldest
        source, so at phone width it lost a line and every row below it rose. It is said
        whenever the list was assembled, the assembly's own time when nothing is older."""
        page = self._page(monkeypatch)
        for oldest in (A._iso(NOW - 900), A._iso(NOW)):
            html = _panel(dict(page, store={"checked_at": A._iso(NOW), "oldest_at": oldest}))
            at = html.index('<p class="att-summary">')
            summary = html[at:html.index("</p>", at)]
            assert ", the oldest " in summary, summary
            tail = summary[summary.index(", the oldest "):]
            assert f'datetime="{oldest}"' in tail, tail

    def test_collapsed_names_the_count_the_read_and_the_oldest_value(self, monkeypatch):
        old = lambda: A.source_result("drift", "Drift", read_at=NOW, took_ms=0,  # noqa: E731
                                      value_at=NOW - 900, checked="checked 9 of 9")
        page = self._page(monkeypatch, old)
        html = _panel(page)
        at = html.index('<p class="att-summary">')
        summary = html[at:html.index("</p>", at)]
        assert "Nothing needs attention" in summary and "2 sources checked" in summary
        # The full list is one click away, each value with its age: on the UX fork (C4452,
        # step 5a) on Settings › System health, which Home's line links to.
        assert "<details open" not in html and "checked 9 of 9" not in html
        assert 'href="/v2/system-health' in html
        evidence = _checked(page)
        assert "checked 9 of 9" in evidence
        assert f'datetime="{A._iso(NOW - 900)}"' in evidence

    def test_the_healthy_line_carries_the_answer_and_the_debug_is_one_level_down(self, monkeypatch):
        """The operator's rule: the one-liner is the answer; read costs are for us, in the
        evidence table, never in the line."""
        page = self._page(monkeypatch)
        html = _panel(page)
        at = html.index('<p class="att-summary">')
        summary = html[at:html.index("</p>", at)]
        assert " ms" not in summary and "api/" not in summary
        # One level down: Settings › System health's What was checked (the UX fork, C4452).
        assert " ms</span>" not in html
        table = _checked(page)
        assert " ms</span>" in table

    def test_a_source_that_did_not_answer_is_a_row(self, monkeypatch):
        """A source that did not answer is itself something needing attention: a ROW, never
        a line in the evidence (the operator, 2026-09-28). On v2 the source makes it
        (`attention.source_result` with an error)."""
        def unreadable():
            return A.source_result("drift", "Drift", read_at=NOW, took_ms=0,
                                   error="the store could not be opened")
        html = _panel(self._page(monkeypatch, unreadable))
        # Home draws no evidence table on the UX fork (C4452, step 5a): the row is the list's.
        rows = html[:html.index('data-mercury-line')]
        assert "Drift could not be read" in rows and "not the same as nothing" in rows
        assert "1 could not be read: Drift" in rows
