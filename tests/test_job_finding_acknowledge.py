"""What a job that ran well FOUND is its own row, acknowledged with a reason for a week (C1791,
the operator, 2026-10-28: a job's own health apart from its finding, "with acknowledge by reason
and expiry").

On the heartbeat check's own journal, as tests/test_job_health.py holds it (a run that found a
device jittering and ended ok), judged by `job_health.job_status` and read through the stored
job-health value, the page and the real route:

- the row is of kind ``finding``, a warning drawn with Acknowledge…, its words naming the verdict
  and the device (C1684), its event the same and never the figures, which move at every run;
- acknowledged, it leaves until a week later, also when the next run prints other figures;
- it comes back at once when the job finds something else, and by itself past the week while the
  job still finds it, naming the acknowledgement that ended;
- a job that FAILS is no finding: it keeps its own row, offers no acknowledgement, and the route
  refuses one.
"""

import calendar
import re
import time

import pytest

from modules import job_health as J
from tests.test_job_health import HEARTBEAT, LOADED, _fail, _found_run, _runner

ROW = "job_health:nmas-heartbeat-check"
WHY = "its own clock spreads the gaps, and its silence is still caught"
WEEK = 7 * 86400


def _jitter(device="edge1", lo="403.1", hi="532.0"):
    return (f"JITTER {device}: window 1571 s, but gaps are now {lo}-{hi} s; its rule still fires "
            "on 1571 s of silence, so it is caught within about 27 min")


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


@pytest.fixture
def runs(tmp_path, monkeypatch):
    """``runs(journal)``: the reader's stored job health is that journal's judgement, now; Needs
    attention with that source alone."""
    from modules import attention, reader_job
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    real, held = reader_job.read_cached, {}

    def store(journal):
        now = time.time()
        job = J.job_status(HEARTBEAT, now, _runner(LOADED, journal))
        held["doc"] = {"last_good": {"value": {"health": {"jobs": [job]}}, "value_at": _iso(now),
                                     "took_ms": 5},
                       "stale_after_seconds": 3600}
        return job

    monkeypatch.setattr(reader_job, "read_cached",
                        lambda name: {"state": "ok", "doc": held["doc"]}
                        if name == attention.JOB_HEALTH_READER else real(name))
    monkeypatch.setattr(reader_job, "health_rows", lambda *a, **k: [])
    monkeypatch.setattr(attention, "SOURCES", [attention.job_health_source])
    return store


def _found(*findings):
    return _found_run(time.time() - 60, list(findings))


def _page():
    from app import app
    from routes.v2 import _attention
    with app.test_request_context("/v2/attention"):
        return _attention()


def _row():
    return next((r for r in _page()["mercury"] if r["id"] == ROW), None)


def _client():
    from app import app
    app.config["TESTING"] = True
    return app.test_client()


def _ack(event="JITTER edge1", why=WHY):
    return _client().post("/attention/acknowledge", json={"row": ROW, "event": event, "why": why})


class TestTheRow:
    def test_it_is_a_finding_drawn_with_its_acknowledge(self, runs):
        assert runs(_found(_jitter()))["state"] == "found"
        r = _row()
        assert (r["kind"], r["level"], r["event"]) == ("finding", "warning", "JITTER edge1")
        assert r["what"] == "nmas-heartbeat-check ran and found: JITTER edge1"
        assert r["clears"]["ways"] == ["resolves", "acknowledge"]
        html = _client().get("/v2/system-health/list").get_data(as_text=True)
        form = re.search(rf'<div class="att-ack"[^>]*data-row="{ROW}" data-event="([^"]+)"', html)
        assert form and "Why this can wait a week" in html
        # Pressed: the event the page drew is the one its route takes and records.
        from modules.acknowledgements import read
        assert _ack(event=form.group(1)).status_code == 200
        assert [(a["row"], a["event"]) for a in read()["rows"]] == [(ROW, "JITTER edge1")]

    def test_two_findings_are_one_event_whatever_their_order(self):
        from modules.attention import finding_event
        one, two = _jitter("edge1"), _jitter("edge2")
        assert finding_event({"findings": [two, one]}) == finding_event({"findings": [one, two]}) \
            == "JITTER edge1; JITTER edge2"

    def test_a_long_list_is_named_in_part_and_counted(self):
        from modules.attention import finding_words
        job = {"unit": "nmas-heartbeat-check",
               "findings": [_jitter(f"edge{n}") for n in range(1, 6)]}
        assert finding_words(job) == ("nmas-heartbeat-check ran and found: JITTER edge1, "
                                      "JITTER edge2, JITTER edge3 and 2 more")

    def test_a_job_that_fails_is_not_a_finding_and_takes_no_acknowledgement(self, runs):
        from modules.acknowledgements import read
        runs("\n".join(_fail(time.time() - s).replace("clab-sync", "nmas-heartbeat-check")
                       for s in (7200, 3600)))
        r = _row()
        assert r["kind"] == "job" and not r.get("acknowledge")
        got = _ack(event=str(r.get("event")))
        assert got.status_code == 409 and read()["state"] == "absent"


class TestAWeek:
    def test_it_leaves_until_a_week_later_whatever_the_next_run_s_figures(self, runs):
        from modules.acknowledgements import read
        runs(_found(_jitter()))
        before = time.time()
        got = _ack()
        assert got.status_code == 200
        words = got.get_json()["words"]
        assert "until a week later" in words and "If the job still finds it by then" in words
        (rec,) = read()["rows"]
        until = calendar.timegm(time.strptime(rec["until"][:19], "%Y-%m-%dT%H:%M:%S"))
        assert rec["why"] == WHY and before + WEEK - 2 <= until <= time.time() + WEEK + 2
        runs(_found(_jitter(lo="398.7", hi="541.9")))
        assert _row() is None
        (gone,) = [a for a in _page()["acknowledged"] if a["id"] == ROW]
        assert WHY in gone["said"]

    def test_something_else_found_shows_at_once(self, runs):
        runs(_found(_jitter()))
        assert _ack().status_code == 200
        runs(_found(_jitter(), _jitter("edge2")))
        assert _row()["event"] == "JITTER edge1; JITTER edge2"

    def test_past_the_week_it_is_back_by_itself_saying_whose_word_ended(self, runs):
        from modules import acknowledgements as ACK
        runs(_found(_jitter()))
        r = _row()
        ACK.record(ROW, r["event"], why=WHY, by="test-person@example.invalid", verified="access",
                   kind="job_health/finding", what=r["what"], expires=ACK.A_WEEK,
                   until_at=time.time() - 60)
        back = _row()
        assert back and "that time has passed" in back["cause"] and WHY in back["cause"]
