"""SDN › Responses' loop log (C1971): the panel draws one run of the loop WHOLE, scrolling in its
box, any earlier run is reachable by its job id and start time, and Download log gives the run
as plain text named for the network and the run (Lab 8 objective 4.2's evidence is a full
3-minute run's log). Through the real app and routes, on tests/test_sdn_connections' store;
the log written by the loop's own `say`, as `start` and `run_pass` write it.
"""
import re
from html import unescape

import pytest

from modules.sdn import loop as LP
from tests.test_sdn_connections import networks  # noqa: F401 - the fixture

T0 = 1_790_000_000.0          # 2026-09-21T14:13:20Z


def a_run(network="Default", t0=T0, passes=40, by="op@example.com"):
    """One run as the loop writes it: its start line naming its job, then *passes* passes of a
    read and a detect line each, 5 s apart, then its stop. The job id it names."""
    job = LP.job_id(network, t0)
    LP.say(network, "start", f"started by {by}, every 5 s, as job {job}", now=t0)
    for p in range(passes):
        LP.say(network, "read", f"pass {p:03d}: read 1 switch(es): 9 flows", now=t0 + 5 * p + 1)
        LP.say(network, "detect", f"pass {p:03d}: nothing new", now=t0 + 5 * p + 2)
    LP.say(network, "stop", f"stopped by {by}", now=t0 + 5 * passes + 3)
    return job


def _logged():
    """Default's loop log as the loop reads it (the newest run, and every run's count): the
    panel and Download draw it, and write no line to it, nor start or stop the loop."""
    return LP.run_log("Default")


@pytest.fixture
def client(networks):  # noqa: F811 - the fixture, used
    import app as A
    return A.app.test_client()


def test_a_run_is_its_start_line_and_every_line_to_the_next_start(networks):  # noqa: F811
    LP.say("Default", "read", "a line written before any recorded start", now=T0 - 100)
    first = a_run(t0=T0, passes=3)
    second = a_run(t0=T0 + 600, passes=2)
    got = LP.run_log("Default")
    assert got["state"] == "ok" and got["job"] == second
    assert [r["job"] for r in got["runs"]] == [second, first, LP.BEFORE_FIRST_START]
    assert [r["count"] for r in got["runs"]] == [2 * 2 + 2, 3 * 2 + 2, 1]
    older = LP.run_log("Default", first)
    assert older["rows"][0]["step"] == "start" and older["rows"][-1]["step"] == "stop"
    assert older["at"] == "2026-09-21T14:13:20Z" and len(older["rows"]) == 8
    missing = LP.run_log("Default", "sdn-loop-default-19700101T000000Z")
    assert missing["state"] == "unknown" and "which holds 3 run(s)" in missing["error"]


def test_the_panel_draws_the_whole_run_in_a_box_that_scrolls(client):
    job = a_run(passes=60)                       # 122 lines, four times the old 30
    logged = _logged()
    html = client.get("/v2/sdn/responses?list=Default").get_data(as_text=True)
    assert _logged() == logged, "drawing the log wrote to it"
    box = re.search(r'<pre class="mono sdn-log"[^>]*>(.*?)</pre>', html, re.S).group(1)
    lines = [ln for ln in box.splitlines() if ln.strip()]
    assert len(lines) == 122, len(lines)
    # Newest first; the person by display name on the page (board E2a), the log kept as written.
    assert lines[0].endswith("stop: stopped by op")
    assert lines[-1].endswith(f"start: started by op, every 5 s, as job {job}")
    assert "All 122 lines of this run, newest first." in html
    # The run's start in the viewer's zone, named (a closed picker shows one choice), its UTC
    # instant on the choice's hover (`_macros.clock_option`).
    assert re.search(re.escape(f'<option value="{job}" selected title="2026-09-21 14:13:20 UTC">'
                               f'{job} · started ') + r"[A-Z][a-z]{2} \d{1,2} \d\d:\d\d:\d\d \S+ ·",
                     html), html[html.find("<select"):][:600]


def test_an_earlier_run_is_reachable_by_its_job_id(client):
    first = a_run(t0=T0, passes=2)
    second = a_run(t0=T0 + 600, passes=5)
    logged = _logged()
    html = client.get("/v2/sdn/responses?list=Default").get_data(as_text=True)
    assert re.search(f'<option value="{second}" selected title="[^"]+ UTC">', html) and \
        re.search(f'<option value="{first}" title="[^"]+ UTC">', html)
    assert 'hx-get="/v2/sdn/log?list=Default"' in html and '<select id="sdn-log-run" ' \
                                                            'name="run">' in html
    part = client.get(f"/v2/sdn/log?list=Default&run={first}").get_data(as_text=True)
    assert re.search(f'<option value="{first}" selected title="[^"]+ UTC">', part)
    assert "All 6 lines of this run" in part and "pass 004" not in part
    gone = client.get("/v2/sdn/log?list=Default&run=sdn-loop-default-19700101T000000Z")
    assert "Couldn't load: no run sdn-loop-default-19700101T000000Z is in Default&#39;s " \
           "loop log" in gone.get_data(as_text=True)
    assert _logged() == logged, "drawing the log wrote to it"


def test_a_run_longer_than_the_panel_says_how_many_it_draws(client, monkeypatch):
    from modules import sdn_ops_page
    monkeypatch.setattr(sdn_ops_page, "LOG_PANEL_LINES", 10)
    a_run(passes=20)                             # 42 lines
    logged = _logged()
    html = client.get("/v2/sdn/responses?list=Default").get_data(as_text=True)
    assert _logged() == logged, "drawing the log wrote to it"
    box = re.search(r'<pre class="mono sdn-log"[^>]*>(.*?)</pre>', html, re.S).group(1)
    assert len([ln for ln in box.splitlines() if ln.strip()]) == 10
    assert "The newest 10 of this run's 42 lines, newest first: Download log has every " \
           "line." in html


def test_download_log_is_the_run_as_text_named_for_the_network_and_the_run(client):
    first = a_run(t0=T0, passes=2)
    a_run(t0=T0 + 600, passes=36)                # a 3-minute run at 5 s
    html = client.get("/v2/sdn/responses?list=Default").get_data(as_text=True)
    href = unescape(re.search(r'<a class="btn btn-small" href="([^"]+)" download', html).group(1))
    r = client.get(href)
    assert r.status_code == 200 and r.mimetype == "text/plain"
    job = LP.job_id("Default", T0 + 600)
    assert r.headers["Content-Disposition"] == f'attachment; filename="{job}.log"'
    assert job.startswith("sdn-loop-default-")                   # the network, then the run
    text = r.get_data(as_text=True).splitlines()
    assert text[0] == f"# Mercury SDN loop log: network Default, run {job}"
    # Premise corrected (C3153): a third header line says people are named as recorded.
    assert text[2] == ("# People are named as recorded: each by the verified identity the "
                       "record keeps, not a display name.")
    assert len(text) == 3 + 36 * 2 + 2
    assert text[3].startswith("2026-09-21T14:23:20Z start:") and text[-1].endswith("stop: "
                                                                                  "stopped by "
                                                                                  "op@example.com")
    older = client.get(f"/v2/sdn/log/download?list=Default&run={first}")
    assert older.headers["Content-Disposition"] == f'attachment; filename="{first}.log"'
    assert len(older.get_data(as_text=True).splitlines()) == 3 + 2 * 2 + 2


def test_download_of_a_run_not_in_the_log_names_it(client):
    a_run(passes=1)
    logged = _logged()
    r = client.get("/v2/sdn/log/download?list=Default&run=sdn-loop-default-19700101T000000Z")
    assert _logged() == logged, "drawing the log wrote to it"
    assert r.status_code == 404 and r.mimetype == "text/plain"
    assert "no run sdn-loop-default-19700101T000000Z is in Default's loop log, which holds " \
           "1 run(s)" in r.get_data(as_text=True)


def test_a_pass_that_read_no_declared_owners_says_so_in_its_log(networks, monkeypatch):  # noqa: F811
    """C4127: the detect pass's answer names when the unauthorised-flow rule read no declared
    external owners (`detect.observe`'s ``owners_note``), and the loop writes it to the pass's
    log, where SDN › Responses draws it; a pass with none to say writes no such line."""
    from modules.sdn import closed_loop as CL
    from tests.test_sdn_modes_loop import NET, collected, observed
    monkeypatch.setattr(CL, "respond_to_threat", lambda *a, **k: {})
    said = ("no declared external flow owners were read: Lab has no committed NSOT export, so "
            "every flow outside Mercury's records is judged, a declared owner's too")

    def with_note(network, got):
        return dict(observed(detections=[])(network, got), owners_note=said)
    out = LP.run_pass(NET, collect=collected, observe=with_note, now=lambda: T0,
                      driver=lambda n, c: {"ok": False, "error": "unused"})
    assert out["ok"], out
    assert [x["words"] for x in out["lines"] if x["step"] == "detect" and said in x["words"]], \
        out["lines"]
    out = LP.run_pass(NET, collect=collected, observe=observed(detections=[]),
                      now=lambda: T0 + 10, driver=lambda n, c: {"ok": False, "error": "unused"})
    assert not [x for x in out["lines"] if "declared external flow owners" in x["words"]]


class TestTheLogIsParsedOnce:
    """C4640: the loop's files are read as kept rows (`records_migrate.file_rows_kept`): a
    read of an unchanged file parses no line, an appended line is in the next answer, each
    answer is the caller's own, and the answer is what a parse of the whole file gives."""

    def _parses(self, monkeypatch):
        import json

        asked = []
        real = json.loads
        monkeypatch.setattr(json, "loads", lambda s, *a, **k: asked.append(1) or real(s, *a, **k))
        return asked

    def _parsed_whole(self, network, name):
        import json

        with open(LP._path(network, name), encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]

    def test_an_unchanged_log_is_parsed_once(self, networks, monkeypatch):  # noqa: F811
        a_run(passes=40)
        first = LP._read("Default", LP.LOG_FILE)
        asked = self._parses(monkeypatch)
        again = LP._read("Default", LP.LOG_FILE)
        n = len(asked)
        assert n == 0
        assert again == first and len(again["rows"]) == 82

    def test_an_appended_line_is_in_the_next_answer_parsed_alone(self, networks,  # noqa: F811
                                                                monkeypatch):
        a_run(passes=5)
        LP._read("Default", LP.LOG_FILE)
        LP.say("Default", "read", "a line appended since", now=T0 + 999)
        asked = self._parses(monkeypatch)
        got = LP._read("Default", LP.LOG_FILE)
        n = len(asked)
        assert n == 1
        assert got["rows"] == self._parsed_whole("Default", LP.LOG_FILE)
        assert got["rows"][-1]["words"] == "a line appended since"

    def test_each_answer_is_the_caller_s_own(self, networks):  # noqa: F811
        a_run(passes=2)
        got = LP._read("Default", LP.LOG_FILE)
        got["rows"][0]["words"] = "changed"
        got["rows"].pop()
        assert LP._read("Default", LP.LOG_FILE)["rows"] == self._parsed_whole("Default",
                                                                              LP.LOG_FILE)

    def test_absent_and_unreadable_stay_apart(self, networks):  # noqa: F811
        assert LP._read("Default", LP.PENDING_FILE) == {"state": "absent", "rows": [],
                                                        "error": ""}
        a_run(passes=1)
        with open(LP._path("Default", LP.LOG_FILE), "a", encoding="utf-8") as fh:
            fh.write("{torn\n")
        got = LP._read("Default", LP.LOG_FILE)
        assert got["state"] == "unreadable" and got["rows"] == []
        assert got["error"].startswith(LP.LOG_FILE)
