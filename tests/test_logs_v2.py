"""OBSERVE › Logs (C652): the network's syslog by device, drawn to History › Query board C
(AskLogs), on real captures of the lab's Loki (tests/fixtures/loki/: three days' counts by
device and mnemonic, and r4's and s3's lines, captured 2026-10-10 and sanitised on the host:
every address mapped into 192.0.2.0/24 or 2001:db8::/32, account names `<user>`).

The reader (modules/readers/logs_summary.py):
- counts each day once, by device and mnemonic, heartbeats left out, unparsed lines apart;
  re-reads today and the last 24 h; fills the past at most 7 days a read, inside the network's
  Logs retention and since the store's first line; drops a day past the retention;
- keeps each device's newest line, and fails the read (never an empty count) when Loki cannot
  be asked.

The page (routes/logs_v2.py, templates/v2/_logs_view.html):
- the sidebar's Logs opens it, never the app's own log;
- the headline and the device table sum the kept days for the range and severity (expected
  counts summed here from the fixture, independently);
- the range says what it can hold: days before the store's first line, days still being
  counted, Loki holding more than the retention states;
- a device opened: its filters, its trend by mnemonic, its lines from Loki newest first and
  masked, a refused filter saying why with nothing asked, the device's own Logs tab one link away;
- each empty state in its own words.
"""

import json
import os
import re
import time

import pytest

from modules import reader_job
from modules.readers import logs_summary as L
from tests.fake_clock import patch_clock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOKI = os.path.join(ROOT, "tests", "fixtures", "loki")
MANAGED = ["r1", "r2", "r3", "r4", "r6", "s1", "s2", "s3", "s4"]


def _fx(name):
    with open(os.path.join(LOKI, name), encoding="utf-8") as fh:
        return json.load(fh)


DAYS = _fx("day_counts.json")["days"]
#: The read happens at noon of the day after the last captured one.
NOW = max(v["time"] for v in DAYS.values()) + 12 * 3600
FIRST_NS = str(int((NOW - 33 * 86400) * 1e9))


class FakeLoki:
    """Answers as the lab's Loki did: each captured day's count at its end, the newest day's
    for today and the last 24 h, r4's and s3's lines, the first line 33 days back."""

    def __init__(self, fail=False):
        self.asked, self.fail = [], fail

    def configured(self):
        return True

    def ask(self, path, **params):
        self.asked.append((path, params))
        if self.fail:
            raise RuntimeError("Loki could not be asked (loki/api/v1/query): connection refused")
        if path.endswith("/query"):
            for v in DAYS.values():
                if str(v["time"]) == params["time"]:
                    return v["answer"]["data"]["result"]
            newest = max(DAYS.values(), key=lambda v: v["time"])
            return newest["answer"]["data"]["result"]
        if params.get("direction") == "forward":
            # A window's first line: none before the store's first, as a real store answers.
            if int(params["end"]) <= int(FIRST_NS):
                return []
            return [{"stream": {}, "values": [[str(max(int(params["start"]), int(FIRST_NS))),
                                              "first"]]}]
        return [s for f in ("lines_r4.json", "lines_s3.json")
                for s in _fx(f)["answer"]["data"]["result"]]


def _read(previous=None, loki=None, retention=730):
    return L.read(list_name="Lab", loki=loki or FakeLoki(), clock=lambda: NOW,
                  previous=previous or {}, retention_days=retention)


def _sum(day, sevmax, devices=MANAGED):
    """Lines at or below *sevmax* in a captured day: summed from the fixture, not the code."""
    n = 0
    for row in DAYS[day]["answer"]["data"]["result"]:
        m = row["metric"]
        sev = re.search(r"-([0-7])-[A-Z0-9_]+$", m.get("mn", ""))
        if m.get("dev") in devices and sev and int(sev.group(1)) <= sevmax:
            n += int(float(row["value"][1]))
    return n


class TestTheReader:
    def test_each_captured_day_is_counted_by_device_and_mnemonic(self):
        v = _read()
        for day in DAYS:
            assert day in v["days"], day
            total = sum(n for mns in v["days"][day].values() for n in mns.values())
            assert total == _sum(day, 7, devices=set(v["days"][day])), day
        assert all(mn.startswith("%") for d in v["days"].values() for m in d.values() for mn in m)

    def test_heartbeats_are_left_out_and_unparsed_lines_kept_apart(self):
        loki = FakeLoki()
        v = _read(loki=loki)
        counts = [p["query"] for path, p in loki.asked if path.endswith("/query")]
        assert counts and all("!~ `%HA_EM-" in q for q in counts)
        rows = DAYS["2026-10-07"]["answer"]["data"]["result"]
        unparsed = sum(int(float(r["value"][1])) for r in rows if not r["metric"])
        assert unparsed and v["unparsed"]["2026-10-07"] == unparsed

    def test_the_store_s_first_day_is_found_walking_back_and_asked_once(self):
        """Measured 2026-10-10: walking forward from 760 days back cost 38.8 s on the host, an
        empty 30-day window about 1.6 s. Walking back asks one empty window, past the start;
        a value that knows its first day asks none."""
        loki = FakeLoki()
        v = _read(loki=loki)
        windows = [p for path, p in loki.asked if p.get("direction") == "forward"]
        assert v["first_day"] == time.strftime("%Y-%m-%d", time.gmtime(int(FIRST_NS) / 1e9))
        assert len(windows) == 3          # 33 days of lines: two windows with lines, one empty
        again = FakeLoki()
        _read(previous=v, loki=again)
        assert not [p for path, p in again.asked if p.get("direction") == "forward"]

    def test_the_past_is_filled_seven_days_a_read_and_carried(self):
        v1 = _read()
        assert len(v1["days"]) == 1 + 7 and v1["days_missing"] == 33 - 7
        v2 = _read(previous=v1)
        assert len(v2["days"]) == 1 + 14
        assert v2["first_day"] == v1["first_day"] == time.strftime(
            "%Y-%m-%d", time.gmtime(int(FIRST_NS) / 1e9))

    def test_the_day_that_was_today_is_asked_again_whole_once_it_ends(self):
        """C1816: a day keeps the count of its last read before midnight unless it is asked
        again whole; the next read asks it from its end and keeps that count."""
        newest = max(DAYS, key=lambda d: DAYS[d]["time"])
        early = {newest: {"r6": {"%SYS-5-CONFIG_I": 1}}}
        older = {d: {"r1": {"%LINK-3-UPDOWN": 1}} for d in DAYS if d != newest}
        loki = FakeLoki()
        v = _read(previous={"today": newest, "days": {**early, **older},
                            "first_day": min(DAYS)}, loki=loki)
        total = sum(n for mns in v["days"][newest].values() for n in mns.values())
        assert total == _sum(newest, 7, devices=set(v["days"][newest])), "the partial count kept"
        ends = [p["time"] for path, p in loki.asked if path.endswith("/query")]
        assert str(DAYS[newest]["time"]) in ends
        # Every other carried day is kept as it was, never asked again.
        assert all(v["days"][d] == older[d] for d in older if d in v["days"])
        assert [p for p in ends if p != str(DAYS[newest]["time"]) and p != str(int(NOW))] == []

    def test_a_day_past_the_retention_is_dropped_and_never_asked(self):
        v = _read(retention=3)
        assert sorted(v["days"]) == sorted(set(v["days"]))
        assert len(v["days"]) == 3 and v["days_missing"] == 0

    def test_each_device_s_newest_line_per_severity(self):
        """The view's Newest follows the severity asked (walked on the host 2026-10-10: a
        notice-level line was drawn as the newest of a table of errors)."""
        v = _read()
        by_sev = {}
        for s in _fx("lines_r4.json")["answer"]["data"]["result"]:
            for t, line in s["values"]:
                sev = re.search(r"%[A-Z0-9_]+(?:-[A-Z0-9_]+)*-([0-7])-[A-Z0-9_]+", line)
                if sev:
                    by_sev[sev.group(1)] = max(by_sev.get(sev.group(1), 0), int(t))
        assert v["newest"]["r4"] == {s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t / 1e9))
                                     for s, t in by_sev.items()}
        assert "s3" in v["newest"]

    def test_loki_unanswered_fails_the_read(self):
        with pytest.raises(RuntimeError, match="connection refused"):
            _read(loki=FakeLoki(fail=True))


# ---------------------------------------------------------------------------- the page

def _store(value, ok=True, name="logs-summary"):
    path = reader_job.store_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    doc = {"last_attempt": {"at": "2026-10-10T21:30:00Z", "ok": ok,
                            "error": "" if ok else "Loki could not be asked"}}
    if value is not None:
        doc["last_good"] = {"value": value, "value_at": "2026-10-10T21:30:00Z"}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


@pytest.fixture
def web(tmp_path, monkeypatch):
    from types import SimpleNamespace
    (tmp_path / "lab").mkdir()
    monkeypatch.setattr("modules.config.get_list_data_dir", lambda name: str(tmp_path / "lab"))
    monkeypatch.setattr("modules.nsot.listref.exists", lambda name: name == "Lab")
    monkeypatch.setattr("modules.readers.adjacencies.lists",
                        lambda: [("Lab", SimpleNamespace(repo_dir=str(tmp_path)), MANAGED)])
    monkeypatch.setattr("modules.reader_job.read_cached_for",
                        lambda name, list_name: reader_job.read_cached(name))
    v1 = _read()
    _store(_read(previous=v1, retention=730))
    import app as A
    yield A.app.test_client()
    os.remove(reader_job.store_path("logs-summary"))


def _stored(name="logs-summary"):
    """The reader's stored value by its bytes (`reader_job.store_path`): the page draws what
    the logs reader holds and runs no read of its own (C3166)."""
    with open(reader_job.store_path(name), "rb") as fh:
        return fh.read()


def _get(web, query=""):
    return web.get(f"/v2/logs/view?list=Lab{query}").get_data(as_text=True)


def _now(monkeypatch):
    patch_clock(monkeypatch, "modules.logs_page", now=lambda: NOW)


def test_syslog_by_device_is_history_s_and_the_sidebar_s_logs_is_the_tail(web):
    """C667: Syslog by device lives at its board's home, History › Query, History active, and
    every link in it leads to the home. C675: the sidebar's Logs is the live tail
    (tests/test_logs_tail.py), Logs active."""
    kept = _stored()
    tail = web.get("/v2/logs?list=Lab").get_data(as_text=True)
    assert re.search(r'<a class="nav-item nav-sub active" href="/v2/logs\?list=Lab"', tail)
    assert 'id="logs-tail"' in tail and "<h2>Syslog by device" not in tail
    for path in ("/v2/history/query/syslog?list=Lab",):
        html = web.get(path).get_data(as_text=True)
        # C4452: Monitoring › Explore, which opens the metrics builder (the fork's step 10b).
        assert re.search(r'<a class="nav-item nav-sub active" '
                         r'href="/v2/history/query/ask/metrics', html), path
        assert re.search(r'<a class="tab on" href="/v2/history\?tab=query&amp;list=Lab" '
                         r'aria-current="page">'
                         r'Query</a>', html), path
        assert "the app&#39;s own" not in html and "<h2>Syslog by device" in html
        assert ">Query</a> › Syslog by device" in html
        assert 'hx-trigger="nmas:logs from:body"' in html
        copy = html.split("data-copy=")[1][:120]
        assert "/v2/history/query/syslog" in copy and "range=" not in copy[:80]
    assert _stored() == kept, "drawing Logs or Syslog by device ran the logs reader"


def test_the_headline_and_table_sum_the_kept_days(web, monkeypatch):
    from tests.test_logs_tail import _loki_asked
    _now(monkeypatch)
    asked = _loki_asked(monkeypatch)
    html = _get(web, "&range=7d")
    days = [d for d in DAYS]
    want = sum(_sum(d, 3) for d in days)
    # Seven days: the three captured, and four the fake answers with the newest captured day.
    newest = max(DAYS, key=lambda d: DAYS[d]["time"])
    want = sum(_sum(d, 3) for d in days) + 4 * _sum(newest, 3)
    m = re.search(r"<strong>(\d+) lines? at error or worse, (\d+) devices?</strong>", html)
    assert m and int(m.group(1)) == want
    assert html.count('class="btn btn-small mono lg-dev"') == int(m.group(2))
    every = re.search(r"<strong>(\d+) lines? at every severity", _get(web, "&range=7d&sev=all"))
    assert int(every.group(1)) > want
    # Summed from the logs reader's kept days: the page asked Loki nothing (C3166).
    assert asked == [], asked


def _row_of(html, device):
    return re.search(rf'<tr class="[^"]*" data-key="lg-{device}">(.*?)</tr>', html, re.S).group(1)


def test_c4570_a_message_classified_on_the_platform_is_counted_apart(web, monkeypatch,
                                                                     tmp_path):
    """C4570 (2), W2 (2026-10-16: one classified message drowned every other line): a device's
    lines say how many are known noise, and its Most frequent is of the rest; another platform's
    device is unchanged."""
    from modules import known_noise

    _now(monkeypatch)
    # The acknowledgement record in this test's folder; the reader stores stay where the
    # fixture wrote them.
    monkeypatch.setattr("modules.acknowledgements._path",
                        lambda: str(tmp_path / "acknowledgements.jsonl"))
    monkeypatch.setattr("modules.readers.platform_facts.facts",
                        lambda: ({"r4": {"image": "vios"}, "r1": {"image": "c8000v"}}, "", ""))
    before = _get(web, "&range=7d&sev=all")
    r4, r1 = _row_of(before, "r4"), _row_of(before, "r1")
    top, top_n = re.search(r'<span class="mono">(%[^<]+)</span> \((\d+)\)', r4).groups()
    assert "known noise" not in before
    known_noise.record("Lab", "r4", "vios", top, [""], why="a vIOS emulation message, not a fault",
                       by="a@example.invalid", verified="access")
    after = _get(web, "&range=7d&sev=all")
    row = _row_of(after, "r4")
    assert f" · {top_n} known noise</span>" in row and f"{top}: classified" in row
    assert re.search(r'<span class="mono">(%[^<]+)</span>', row).group(1) != top
    assert re.search(r"<td>(\d+)<span", row).group(1) == re.search(r"<td>(\d+)<span", r4).group(1)
    assert _row_of(after, "r1") == r1, "another platform's device is as it was"
    assert f"{top_n} lines are known noise" in after or (
        top_n == "1" and "1 line is known noise" in after)
    # History's Withdraw… removes the classification, and the device's lines are counted as
    # heard again: the row is as it was before the classification.
    from modules import acknowledgements as ACK
    w = ACK.handle(known_noise.in_force("Lab")["records"][("vios", top.lstrip("%"))])
    pressed = web.post("/v2/attention/withdraw",
                       data={"row": w["row"], "event": w["event"], "at": w["at"],
                             "why": "the message is a fault on this device after all"})
    assert pressed.status_code == 200, pressed.get_data(as_text=True)
    assert _row_of(_get(web, "&range=7d&sev=all"), "r4") == r4, "withdrawn, counted as heard"


def test_the_range_s_unparsed_lines_are_said_at_any_severity(web, monkeypatch):
    """C1367: lines the fields do not match are counted under no device and carry no
    severity, so a fleet whose lines stop parsing would read as quiet unless the count is said.
    The want is summed from the captured answers (their rows with no device or mnemonic), as the
    headline's is, never from the reader's value."""
    _now(monkeypatch)

    def bare(day):
        return sum(int(float(r["value"][1])) for r in DAYS[day]["answer"]["data"]["result"]
                   if not (r["metric"].get("dev") and r["metric"].get("mn")))

    newest = max(DAYS, key=lambda d: DAYS[d]["time"])
    want = sum(bare(d) for d in DAYS) + 4 * bare(newest)
    assert want, "the captures hold unparsed lines"
    said = re.compile(r"(\d+) lines? in the last 7 d could not be read as a device(?:'|&#39;)s "
                      r"syslog line \(no device name or mnemonic found\), so no row counts "
                      r"(?:it|them), at any severity\.")
    from modules import logs_page
    for sev in ("error", "all"):
        drawn = said.search(_get(web, f"&range=7d&sev={sev}"))
        counted = logs_page.view("Lab", {"range": "7d", "sev": sev})["unparsed"]
        assert counted == want, f"the view's count of the week's unparsed lines at {sev}"
        assert drawn and int(drawn.group(1)) == counted, sev


def test_the_range_says_what_it_can_hold(web, monkeypatch):
    from tests.test_logs_tail import _loki_asked
    _now(monkeypatch)
    asked = _loki_asked(monkeypatch)
    html = _get(web, "&range=120d")
    assert "Part of this range holds nothing yet" in html
    assert "this network keeps logs 730 days" in html
    assert re.search(r"the first \d+ days of this 120-day range were never kept", html)
    assert "still being counted" in html
    assert "Part of this range" not in _get(web, "&range=24h")
    assert asked == [], "what a range can hold is said from what was kept, never asked"


def test_loki_holding_more_than_the_setting_says_is_said(web, monkeypatch):
    _now(monkeypatch)
    from tests.test_logs_tail import _loki_asked
    _store(_read(retention=10))
    asked = _loki_asked(monkeypatch)
    html = _get(web, "&range=7d")
    assert "older than this network's Logs retention (10 days) says" in html
    assert asked == [], asked


def test_a_device_opened_draws_its_filters_trend_and_lines(web, monkeypatch):
    _now(monkeypatch)
    lines = _fx("lines_r4.json")["answer"]
    asked = []

    def get(self, path, **params):
        asked.append(params)

        class R:
            def json(self_inner):
                return lines
        return {"ok": True, "response": R()}
    monkeypatch.setattr("modules.integrations.loki.LokiIntegration._get", get)
    monkeypatch.setattr("modules.logs_page._OLDER", {})
    html = _get(web, "&range=7d&sev=all&d=r4")
    assert "aria-label=\"Filter r4's lines\"" in html and "Trend by mnemonic" in html
    assert html.count('<polyline class="lg-line') >= 1
    assert "%DBAL-4-DELAYED_BATCH" in html
    assert "href=\"/v2/device/r4?list=Lab&amp;tab=logs\">Open r4's Logs tab" in html
    # C3166: the region draws what the logs-tail reader holds (nothing here: it has not read)
    # and asks Loki nothing; the lines before it are the part it loads once drawn.
    assert asked == []
    older = re.search(r'<tbody id="lg-older" hx-get="([^"]+)" hx-trigger="load"', html)
    assert older and "Loading older lines" in html
    part = web.get(older.group(1).replace("&amp;", "&")).get_data(as_text=True)
    # Each line's time drawn by the clock in the viewer's zone, its instant in datetime (C3290).
    # Every row, a single line's or a run's (C3522: r4's delayed batches, alike but for their
    # counters, fold), newest first; the rows hold the part's 50 lines.
    rows = re.findall(r'<tr(?: class="lg-run"[^>]*)?><td class="mono"><time class="clock" '
                      r'datetime="([^"]+)"', part)
    runs = [int(n) for n in re.findall(
        r'<span class="lg-run-n"> ×(\d+)(?: alike \(numbers differ\))?</span>', part)]
    assert len(rows) - len(runs) + sum(runs) == 50, (len(rows), runs)
    assert rows == sorted(rows, reverse=True)
    assert "the next 50" in part
    q = asked[-1]["query"]
    assert '|= "r4:"' in q and "!~ `%HA_EM-" in q and int(asked[-1]["limit"]) == 50
    span = (int(asked[-1]["end"]) - int(asked[-1]["start"])) / 1e9
    assert span <= 30 * 86400 + 1


def test_a_refused_filter_says_why_and_asks_nothing(web, monkeypatch):
    _now(monkeypatch)
    asked = []
    monkeypatch.setattr("modules.integrations.loki.LokiIntegration._get",
                        lambda *a, **k: asked.append(a) or pytest.fail("Loki was asked"))
    assert "the text may not hold a quote, a backtick" in _get(web, "&d=r4&text=a%60b")
    assert "is not a mnemonic" in _get(web, "&d=r4&mn=nope")
    assert "is not a time this reads" in _get(web, "&d=r4&from=yesterday")
    assert "is not a device of Lab" in _get(web, "&d=r9")
    assert asked == [], "a refused filter asked Loki"


@pytest.mark.parametrize("value,ok,words", [
    (None, True, "Syslog by device: not counted yet"),
    ({"configured": False}, True, "Loki is not configured for this network"),
])
def test_each_state_has_its_words(web, value, ok, words):
    _store(value, ok)
    kept = _stored()
    assert words in _get(web)
    assert _stored() == kept, "drawing the state ran the logs reader"


def test_with_nothing_to_count_its_sentence_says_why_under_the_title(web):
    """Stage 5 step 6, the survey's Syslog line ("one banner"; "say 'Not read yet' under the
    title"): never counted, or with no log store, the view's answer is the sentence under its
    title in plain words (never "the logs reader", "reads Loki"), with where to set the store
    as a link, and no box says it again; drawing it writes nothing."""
    _store(None, ok=False)
    html = _get(web)
    said = re.search(r'<p class="doc-summary" data-said data-not-read>(.*?)</p>', html, re.S)
    assert said and said.start() > html.index("</h2>"), "the sentence under the title"
    assert said.group(1) == ("Syslog by device: not counted yet, the last attempt failed (Loki "
                             "could not be asked). Mercury counts each device's lines every 5 "
                             "minutes, and this view fills itself when it has.")
    assert "notice-warn" not in html and "logs reader" not in html and "reads Loki" not in html
    path = reader_job.store_path("logs-summary")
    _store({"configured": False})
    with open(path, "rb") as fh:
        kept = fh.read()
    html = _get(web)
    from modules import logs_page
    why = logs_page.stored("Lab")["why"]
    assert (f'<p class="doc-summary" data-said>Syslog by device can\'t be shown: {why}. Set its '
            'log store in <a href="/v2/settings/network/Lab?tab=integrations" '
            'data-set-integration>Settings › Lab › Integrations</a>.</p>') in html
    assert "notice-warn" not in html and "no logs to ask here" not in html
    with open(path, "rb") as fh:
        assert fh.read() == kept, "drawing it wrote nothing"


def test_c966_the_older_lines_say_loki_s_own_reason(monkeypatch):
    """C966: the Logs page's older lines, refused by Loki, say its reason beside the status
    (`integrations.base.error_words`), as the device's Logs tab does."""
    from modules import device_logs, logs_page
    from modules.integrations.loki import LokiIntegration

    now = time.time()
    monkeypatch.setattr(logs_page, "_devices", lambda name: ["r3"])
    monkeypatch.setattr(device_logs, "selector",
                        lambda dev, start=None, client=None: '{job="syslog", host="r3"}')
    monkeypatch.setattr(LokiIntegration, "_get", lambda self, path, **p: {
        "ok": False, "error": "HTTP 400", "status": 400, "detail": "parse error at line 1"})
    s = logs_page.ask({"d": "r3", "before": str(int((now - 3600) * 1e9))})
    got = logs_page._older("Lab", s, now)
    assert got["errors"] == [
        "Loki could not be asked for r3's lines: HTTP 400 (parse error at line 1)"], got
