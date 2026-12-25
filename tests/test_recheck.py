"""A fix made through Mercury re-runs the check that raised its row, and the row offers Run the
check again (the operator's overnight item 9, 2026-11-12; modules/reader_wakes.py,
modules/recheck.py).

(1) An operation's announcements, however many in a burst, run each reader its keys name ONCE,
    through `reader_job.request_run`, after the burst's debounce; a mark after the run opens the
    next burst. Counted, never timed: the debounce's timer is replaced and fired by hand.
(2) A person's press runs the row's reader through the same run path, recorded as their
    request; refused, naming both operands, while it runs (a scheduled run included), within its
    minimum spacing, or inside its backoff; the row is drawn again on the fresh read: gone when
    it no longer finds the problem, still there with the new reading's age when it does.
(3) Where the control sits: on the row's Details line beside the reading's age, never beside
    the row's one action; busy on itself while the run is owed; declared as a not-device route.
"""

import os
import types

import pytest

from modules import attention as A
from modules import invalidation as I
from modules import reader_job, reader_wakes as W
from modules import recheck as RC

from tests.attention_alone import no_stored_incidents  # noqa: F401,E402 (the fixture)

pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp", "no_stored_incidents")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "t-recheck"


class _Inline:
    """`threading.Thread` for `request_run`'s run: the run happens at `start`, so a test
    counts it without waiting on a clock."""

    def __init__(self, target=None, name=None, daemon=None, args=(), kwargs=None):
        self._target, self._args, self._kwargs = target, args, kwargs or {}

    def start(self):
        self._target(*self._args, **self._kwargs)


@pytest.fixture
def inline(monkeypatch):
    monkeypatch.setattr(reader_job, "threading",
                        types.SimpleNamespace(Thread=_Inline, Lock=reader_job.threading.Lock,
                                              Event=reader_job.threading.Event))


@pytest.fixture
def announced(monkeypatch):
    got = []
    monkeypatch.setattr(I, "_emitter", lambda event, msg: got.append(msg))
    return got


@pytest.fixture
def planted(monkeypatch, inline, announced):
    """A registered reader whose read returns what the test sets, counting its reads; the
    readers "running" in this process; no press or end left over from another test."""
    state = {"bad": True, "reads": 0, "during": None}

    def read():
        state["reads"] += 1
        if state["during"]:
            state["during"]()                 # a press while this run is in progress (C3361)
        return {"bad": state["bad"]}

    reader_job.register(reader_job.Reader(
        name=NAME, what="a planted check", endpoints=("api/planted",), interval_seconds=3600,
        interval_basis="the test's own choice", read=read, invalidates=("logs",)))
    monkeypatch.setattr(reader_job, "running", lambda name: True)
    monkeypatch.setattr(reader_job, "_REQUESTS", {})
    yield state
    reader_job.unregister(NAME)


@pytest.fixture(autouse=True)
def _no_press_left_over(monkeypatch):
    """No press's end, joined run or read answered is left from another test (memory only).
    The three records C3361 added are set even where the module lacks them (`raising=False`),
    so on a parent without them each test's own body runs, and fails, rather than this
    fixture erroring first (scripts/nmas-red-green reads a setup error as not red);
    `test_the_isolated_records_exist` holds that the module has each one."""
    monkeypatch.setattr(RC, "_ENDED", {})
    monkeypatch.setattr(RC, "_JOINED", {}, raising=False)
    monkeypatch.setattr(RC, "_CHECKED", {}, raising=False)
    monkeypatch.setattr(reader_job, "_AT_RUN_END", {}, raising=False)


def test_the_isolated_records_exist():
    # The fixture above sets these with raising=False, so while it runs they exist whatever
    # the module says; a record renamed would leave the real one shared between tests. So each
    # is read from the module's own source: a top-level assignment of that name.
    import ast
    import inspect
    for mod, name in ((RC, "_JOINED"), (RC, "_CHECKED"), (reader_job, "_AT_RUN_END")):
        tree = ast.parse(inspect.getsource(mod))
        names = {t.id for node in tree.body if isinstance(node, (ast.Assign, ast.AnnAssign))
                 for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
                 if isinstance(t, ast.Name)}
        assert name in names, f"{mod.__name__} assigns no top-level {name}"


def _attempt_by(kind: str, by: str = ""):
    """Rewrite the planted reader's stored last attempt as caused by *kind* (and *by*)."""
    import json

    path = reader_job.store_path(NAME)
    doc = json.loads(open(path, encoding="utf-8").read())
    doc["last_attempt"]["trigger"] = {"kind": kind, "by": by, "run": "t1"}
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc))


def _attempt_at(seconds_ago: float, now: float, **extra):
    """Rewrite the planted reader's stored last attempt to *seconds_ago* before *now*."""
    import json

    path = reader_job.store_path(NAME)
    doc = json.loads(open(path, encoding="utf-8").read())
    doc["last_attempt"]["at"] = reader_job._iso(now - seconds_ago)
    doc.update(extra)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc))


# ---------------------------------------------------------------------------
# (1) An operation's end runs exactly the readers its keys name, once per burst
# ---------------------------------------------------------------------------

class TestAnOperationsEndRunsItsReadersOncePerBurst:
    @pytest.fixture
    def asked(self, monkeypatch):
        import modules.readers  # noqa: F401  (registers every reader)
        for name in os.listdir(os.path.join(ROOT, "modules", "readers")):
            if name.endswith(".py") and name != "__init__.py":
                __import__(f"modules.readers.{name[:-3]}")
        runs, timers = [], []
        monkeypatch.setattr(reader_job, "running", lambda name: True)
        monkeypatch.setattr(reader_job, "request_run",
                            lambda reader, by, **kw: runs.append((reader.name, by, kw["kind"]))
                            or {"started": True, "run": "r"})
        monkeypatch.setattr(W, "_schedule", lambda seconds, fn: timers.append((seconds, fn)))
        monkeypatch.setattr(W, "_BURSTS", {})
        monkeypatch.setattr(I, "_emitter", lambda event, msg: None)
        return types.SimpleNamespace(runs=runs, timers=timers)

    def test_a_burst_of_announcements_runs_each_named_reader_once(self, asked):
        # A Save's end announces its keys; a deploy's devices announce theirs, again and again.
        burst = [("save", I.ANNOUNCERS["save"])] + [("deploy-job", ("deploy_job", "goldens"))] * 4
        for by, keys in burst:
            I.announce(list(keys), by)
        named = W.readers_for({k for _by, keys in burst for k in keys})
        assert named and "baseline-usability" in named and "netbox-lag" in named
        assert asked.runs == [], "nothing runs before the burst's debounce ends"
        assert sorted(W.pending()) == named
        assert {s for s, _fn in asked.timers} == {W.debounce_s()}
        assert len(asked.timers) == len(named), "one timer per reader's burst, not per mark"
        for _s, fn in asked.timers:
            fn()
        assert sorted(n for n, _b, _k in asked.runs) == named, "each exactly once"
        assert {k for _n, _b, k in asked.runs} == {"after_operation"}
        by = dict((n, b) for n, b, _k in asked.runs)["baseline-usability"]
        assert by == "save and deploy-job", by
        assert W.pending() == {}

    def test_a_mark_after_the_run_opens_the_next_burst(self, asked):
        I.announce(["rotation"], "rotation")
        first = list(asked.timers)
        for _s, fn in first:
            fn()
        n = len(asked.runs)
        assert n == len(W.readers_for(["rotation"])) > 0
        I.announce(["rotation"], "rotation")
        assert len(asked.timers) == 2 * len(first), "a second burst schedules again"
        for _s, fn in asked.timers[len(first):]:
            fn()
        assert len(asked.runs) == 2 * n

    def test_a_timer_that_fires_twice_runs_nothing_more(self, asked):
        I.announce(["restarts"], "restarts.planned")
        named = W.readers_for(["restarts"])
        assert len(asked.timers) == len(named) > 0
        for _s, fn in asked.timers:
            fn()
            fn()
        assert sorted(n for n, _b, _k in asked.runs) == named

    def test_a_run_in_progress_at_the_burst_s_end_is_followed_by_one_more(self, asked,
                                                                         monkeypatch):
        after = []
        monkeypatch.setattr(reader_job, "request_run",
                            lambda reader, by, **kw: {"started": False, "run": "x"})
        monkeypatch.setattr(W, "_after", lambda reader, by: after.append((reader.name, by)))
        I.announce(["restarts"], "restarts.planned")
        for _s, fn in asked.timers:
            fn()
        assert ("restarts", "restarts.planned") in after

    def test_a_reader_s_own_announcement_marks_nothing(self, asked):
        reader_job.announce_via_page(["baselines"], "baseline-usability", True)
        assert asked.timers == [] and W.pending() == {}

    def test_the_cause_names_every_operation_of_the_burst(self):
        assert W._by_words(["a"]) == "a"
        assert W._by_words(["a", "b", "c"]) == "a, b and c"
        assert W._by_words(["a", "b", "c", "d", "e"]) == "a, b and 3 more"


# ---------------------------------------------------------------------------
# (2) The press: its own run path, its refusals, and the row on the fresh read
# ---------------------------------------------------------------------------

def _source():
    """A Needs attention source standing on the planted reader's stored value, as every
    reader-backed source does (`source_result(..., reader=...)`)."""
    got = reader_job.read_cached(NAME)
    good = ((got.get("doc") or {}).get("last_good") or {})
    value_at = reader_job._parse_iso(good.get("value_at"))
    rows = []
    if (good.get("value") or {}).get("bad"):
        rows = [A.row(source="job_health", kind="job", key="planted.service",
                      what="planted.service failed", cause="the planted check found it",
                      action={"label": "Open the planted service and read why it failed"},
                      level="warning")]
    return A.source_result("job_health", "Job health", read_at=value_at or 0, took_ms=1,
                           rows=rows, value_at=value_at, checked="the planted check",
                           reader=NAME)


def _rows():
    return [r for r in A.needs_attention(sources=[_source])["rows"]
            if r["id"] == "job_health:planted.service"]


class TestThePress:
    def test_it_runs_the_reader_through_its_own_path_recorded_as_the_person_s(self, planted,
                                                                             announced):
        got = RC.ask(NAME, "operator@example.com")
        assert got["ok"] and got["started"] and planted["reads"] == 1
        doc = reader_job.read_cached(NAME)["doc"]
        trigger = doc["last_attempt"]["trigger"]
        assert trigger["kind"] == "request" and trigger["by"] == "operator@example.com"
        assert trigger["run"] == got["run"]
        # The reader's own announcement (rule 13: a run on request always announces), then the
        # list told to draw the control again.
        bys = [m["by"] for m in announced]
        assert bys == [f"reader:{NAME}", RC.ANNOUNCER], bys
        assert RC._ENDED[NAME]["ok"] is True

    def test_the_row_stays_with_its_new_reading_on_a_read_that_still_finds_it(self, planted):
        reader_job.run_once(RC._reader(NAME))
        (before,) = _rows()
        assert before["reader"] == NAME
        import time
        now = time.time()
        _attempt_at(3600, now)
        _rewrite_value_at(3600, now)
        (old,) = _rows()
        assert RC.ask(NAME, "")["ok"]
        (after,) = _rows()
        assert reader_job._parse_iso(after["read_at"]) > reader_job._parse_iso(old["read_at"]), (
            old["read_at"], after["read_at"])
        assert planted["reads"] == 2

    def test_the_row_clears_on_a_read_that_no_longer_finds_it(self, planted):
        reader_job.run_once(RC._reader(NAME))
        assert len(_rows()) == 1
        import time
        _attempt_at(3600, time.time())
        planted["bad"] = False
        assert RC.ask(NAME, "")["ok"]
        assert _rows() == []

    def test_a_reader_already_running_is_not_run_twice(self, planted, monkeypatch):
        reader_job.run_once(RC._reader(NAME))
        import time
        _attempt_at(3600, time.time())
        reads = planted["reads"]
        monkeypatch.setitem(reader_job._IN_PROGRESS, NAME,
                            {"since": time.time() - 4, "kind": "scheduled", "by": "", "run": ""})
        got = RC.ask(NAME, "")
        # C3361: a run the person did not start is joined (busy until it ends), not refused.
        assert got["ok"] and got["joined"] and not got["started"]
        assert got["since"] and got["cause"] == "the scheduled check"
        assert planted["reads"] == reads, "joined, never queued behind the run"

    def test_a_press_while_another_press_runs_is_refused(self, planted, monkeypatch):
        import time
        # The person's own press, in another tab (C3361: another person's is joined instead).
        monkeypatch.setitem(reader_job._REQUESTS, NAME,
                            {"run": "abc", "by": "operator@example.com", "since": time.time(),
                             "done": False})
        got = RC.ask(NAME, "operator@example.com")
        assert not got["ok"] and got["refused"] == "running" and planted["reads"] == 0
        assert got["operands"]["cause"] == "checked on your request"

    def test_within_its_minimum_spacing_it_is_refused_naming_both(self, planted):
        reader_job.run_once(RC._reader(NAME))
        import time
        now = time.time()
        _attempt_at(5, now)
        # The person's own read (C3361: a read they did not start is the answer instead).
        _attempt_by("request", "")
        got = RC.ask(NAME, "", now=now)
        assert not got["ok"] and got["refused"] == "spacing" and planted["reads"] == 1
        o = got["operands"]
        assert o["spacing"] == RC.spacing_s(RC._reader(NAME)) == reader_job.BACKOFF_FIRST_SECONDS
        assert o["ago"] == 5 and o["last"] == reader_job._iso(now - 5)
        assert o["next"] == reader_job._iso(now - 5 + o["spacing"])
        # Just past it, it runs.
        assert RC.ask(NAME, "", now=now - 5 + o["spacing"] + 1)["ok"]

    def test_a_reader_faster_than_the_spacing_is_spaced_by_its_interval(self):
        fast = types.SimpleNamespace(interval_seconds=5)
        assert RC.spacing_s(fast) == 5

    def test_inside_its_backoff_it_is_refused_naming_both(self, planted):
        reader_job.run_once(RC._reader(NAME))
        import time
        now = time.time()
        _attempt_at(20, now, retry={"in_seconds": 60, "why": "nothing answered"})
        got = RC.ask(NAME, "", now=now)
        assert not got["ok"] and got["refused"] == "backoff" and planted["reads"] == 1
        o = got["operands"]
        assert o["last"] == reader_job._iso(now - 20) and o["next"] == reader_job._iso(now + 40)

    def test_an_unknown_name_and_a_process_without_readers_are_refused(self, planted,
                                                                       monkeypatch):
        got = RC.ask("no-such-check", "")
        assert got["refused"] == "unknown" and got["operands"]["asked"] == "no-such-check"
        monkeypatch.setattr(reader_job, "running", lambda name: False)
        got = RC.ask(NAME, "")
        assert got["refused"] == "not_here" and planted["reads"] == 0

    def test_a_configuration_s_store_runs_its_reader(self, planted):
        assert RC.ask(f"{NAME}@branch", "")["reader"] == NAME and planted["reads"] == 1


def _rewrite_value_at(seconds_ago: float, now: float):
    import json

    path = reader_job.store_path(NAME)
    doc = json.loads(open(path, encoding="utf-8").read())
    doc["last_good"]["value_at"] = reader_job._iso(now - seconds_ago)
    doc["last_good"]["read_started"] = now - seconds_ago
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(doc))


# ---------------------------------------------------------------------------
# The control's state, from memory only
# ---------------------------------------------------------------------------

class TestTheControlIsBusyUntilTheAnswerIsDrawn:
    def test_owed_while_the_run_is_not_done(self, monkeypatch):
        import time
        monkeypatch.setattr(reader_job, "_REQUESTS",
                            {NAME: {"run": "r1", "by": "", "since": time.time(), "done": False}})
        assert RC.state(NAME)["busy"] is True

    def test_done_and_stored_but_not_yet_in_the_held_list_is_still_busy(self, monkeypatch):
        import time
        now = time.time()
        monkeypatch.setattr(reader_job, "_REQUESTS",
                            {NAME: {"run": "r1", "by": "", "since": now - 2, "done": True}})
        monkeypatch.setattr(RC, "_ENDED", {NAME: {"run": "r1", "ok": True, "error": "",
                                                  "at": now - 1}})
        old = reader_job._iso(now - 600)
        assert RC.state(NAME, old, now=now)["busy"] is True
        assert RC.state(NAME, reader_job._iso(now - 2), now=now) is None, "drawn: idle"
        assert RC.state(NAME, old, now=now + RC.SETTLE_S + 1) is None, "past the settle"

    def test_a_failed_run_says_so(self, monkeypatch):
        import time
        now = time.time()
        monkeypatch.setattr(reader_job, "_REQUESTS",
                            {NAME: {"run": "r1", "by": "", "since": now - 2, "done": True}})
        monkeypatch.setattr(RC, "_ENDED", {NAME: {"run": "r1", "ok": False,
                                                  "error": "ConnectionRefusedError: refused",
                                                  "at": now - 1}})
        assert RC.state(NAME, now=now)["failed"] == "ConnectionRefusedError: refused"

    def test_a_run_no_press_started_draws_nothing_once_done(self, monkeypatch):
        import time
        monkeypatch.setattr(reader_job, "_REQUESTS",
                            {NAME: {"run": "w1", "by": "save", "since": time.time(),
                                    "done": True}})
        monkeypatch.setattr(RC, "_ENDED", {})
        assert RC.state(NAME) is None


# ---------------------------------------------------------------------------
# (3) Where it sits, the route and its declarations
# ---------------------------------------------------------------------------

class TestWhereItSits:
    def test_a_row_carries_the_reader_its_reading_came_from(self):
        def src():
            return A.source_result("job_health", "Job health", read_at=2_000_000_000.0,
                                   took_ms=1, value_at=1_999_999_000.0, checked="read",
                                   reader="job-health", rows=[
                                       A.row(source="job_health", kind="job", key="x.service",
                                             what="x.service failed", cause="it failed",
                                             action={"label": "Open x and read why"},
                                             level="warning"),
                                       A.row(source="job_health", kind="job",
                                             key="reader:netbox-secrets",
                                             what="reader:netbox-secrets failing",
                                             cause="its read failed",
                                             action={"label": "Read its error"},
                                             level="warning")])
        # Every row raised: a reader's liveness row is Mercury's own on the UX fork (C4452,
        # step 5a), drawn by the same list on Settings › System health.
        page = A.needs_attention(sources=[src])
        rows = {r["id"]: r for r in page["rows"] + page["mercury"]}
        assert rows["job_health:x.service"]["reader"] == "job-health"
        # C3241: a reader's liveness row runs that reader itself, its run's end telling job
        # health to judge it again (below), where it offered no Run the check again.
        assert rows["job_health:reader:netbox-secrets"]["reader"] == "netbox-secrets"

    def test_an_unreadable_source_s_row_carries_the_reader_it_could_not_read(self):
        """C3068: the fix-it board's step 1 failure state, "Couldn't read Grafana's alerts:
        <why>" [Read again]. A source whose reader holds no value is a row of its own, and it
        is the row a person most needs to ask again, so it carries its reader as a read row
        does; another network's Grafana carries its own store, never Default's."""
        failed = {"state": "missing", "why": "the reader has not stored a value", "doc": {}}
        default = A.grafana_source(cached=failed, configuration={"id": "default",
                                                                 "lists": ["Default"]})
        branch = A.grafana_source(cached=failed, configuration={"id": "branch",
                                                                "lists": ["Branch"]})
        assert default["state"] == branch["state"] == "unreadable"
        assert default["reader"] == "grafana-alerts"
        assert branch["reader"] == "grafana-alerts@branch"
        page = A.needs_attention(sources=[lambda: branch])
        (r,) = [r for r in page["rows"] + page["mercury"] if r["kind"] == "unreadable"]
        assert r["reader"] == "grafana-alerts@branch", (
            "the unreadable row offers Run the check again of the reader it could not read")

    def test_a_read_configuration_s_rows_name_its_own_store(self):
        """A row another network's Grafana raised runs that network's reader again, not
        Default's (C3068)."""
        good = {"state": "ok", "doc": {"last_good": {
            "value_at": "2026-12-10T20:00:00Z",
            "value": {"rules": [{"uid": "u1", "title": "Rule one", "health": "nodata"}],
                      "alerting": [], "counts": {"rules": 1, "no_data": 1}}}}}
        got = A.grafana_source(cached=good, configuration={"id": "branch", "lists": ["Branch"]})
        assert got["state"] == "read" and got["reader"] == "grafana-alerts@branch"

    def test_every_reader_backed_source_names_its_reader_when_it_holds_no_value(
            self, monkeypatch):
        """Each source that reads a reader's stored value (`reader_job.read_cached(<name>)`)
        passes that reader on its unreadable result too (C3068's survey: 17 sources). The
        population is every source in `A.SOURCES` whose body asks `read_cached`, found by
        parsing; each is run with the cache answering nothing, and its result must name the
        reader it asked."""
        import ast
        import inspect
        import textwrap

        asked = []

        def missing(name):
            asked.append(name)
            return {"state": "missing", "why": "never read", "doc": {}}

        monkeypatch.setattr(reader_job, "read_cached", missing)
        readers_of = {}
        for src in A.SOURCES:
            fn = getattr(src, "func", src)
            try:
                tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
            except (OSError, TypeError):
                continue
            if any(isinstance(n, ast.Attribute) and n.attr == "read_cached"
                   for n in ast.walk(tree)):
                readers_of[fn.__name__] = src
        assert len(readers_of) >= 15, f"the population shrank: {sorted(readers_of)}"
        unnamed, judged = [], []
        for name, src in sorted(readers_of.items()):
            del asked[:]
            try:
                got = src()
            except Exception:                       # noqa: BLE001 (its own test's concern)
                continue
            if got.get("state") != "unreadable" or not asked:
                continue
            judged.append(name)
            if got.get("reader") not in asked:
                unnamed.append(f"{name}: asked {asked}, named {got.get('reader')!r}")
        assert len(judged) >= 12, f"too few sources reached their unreadable path: {judged}"
        assert not unnamed, unnamed

    def test_a_row_from_a_live_source_carries_none(self):
        def src():
            return A.source_result("drift", "Drift", read_at=2_000_000_000.0, took_ms=1,
                                   checked="read", rows=[
                                       A.row(source="drift", kind="drifted", key="r1",
                                             what="r1 has drifted", cause="a line changed",
                                             action={"label": "Open r1 and review the drift"},
                                             level="warning", devices=["r1"])])
        (r,) = A.needs_attention(sources=[src])["rows"]
        assert "reader" not in r

    def test_it_is_on_the_details_line_never_beside_the_row_s_action(self):
        page = open(os.path.join(ROOT, "templates", "v2", "_attention.html"),
                    encoding="utf-8").read()
        meta = page.split('class="att-meta"')[1].split("</p>")[0]
        assert "recheck(r.reader, r.recheck, row=r.id)" in meta
        primary = page.split("{%- macro primary(r, nets) -%}")[1].split("{%- endmacro -%}")[0]
        assert "recheck" not in primary
        assert page.count("recheck(") == 1

    def test_pressed_on_the_page_it_runs_the_check_and_the_item_is_drawn_again(
            self, planted, monkeypatch):
        """The list as a person gets it (GET /v2/attention), its control pressed as the page
        presses it (its own hx-post and hx-vals), and the list drawn again on the fresh read:
        still there with the new reading, then gone once the read no longer finds it."""
        import html
        import json
        import re
        import time

        import app as APP

        live = A.needs_attention
        monkeypatch.setattr(A, "needs_attention", lambda sources=None: live(sources=[_source]))
        reader_job.run_once(RC._reader(NAME))
        _attempt_at(3600, time.time())
        _rewrite_value_at(3600, time.time())
        client = APP.app.test_client()
        page = client.get("/v2/attention").get_data(as_text=True)
        assert page.count('class="att-recheck') == 1
        meta = page.split('class="att-meta"')[1].split("</p>")[0]
        assert 'class="att-recheck' in meta, "on the Details line, beside the reading's age"
        control = meta.split('class="att-recheck')[1]
        post = re.search(r'hx-post="([^"]+)"', control).group(1)
        vals = json.loads(html.unescape(re.search(r"hx-vals='([^']+)'", control).group(1)))
        assert 'data-manual="needs-attention#run-the-check-again"' in control
        before = re.search(r'read <time class="stamp" datetime="([^"]+)"', meta).group(1)

        r = client.post(post, data=vals)
        assert r.status_code == 202 and planted["reads"] == 2
        assert 'aria-busy="true"' in r.get_data(as_text=True), "busy on itself"
        meta = client.get("/v2/attention").get_data(as_text=True).split(
            'class="att-meta"')[1].split("</p>")[0]
        after = re.search(r'read <time class="stamp" datetime="([^"]+)"', meta).group(1)
        assert after > before, (before, after)

        _attempt_at(3600, time.time())
        planted["bad"] = False
        assert client.post(post, data=vals).status_code == 202 and planted["reads"] == 3
        assert 'data-recheck="' not in client.get("/v2/attention").get_data(as_text=True)

    def test_a_run_still_owed_draws_the_control_busy_on_the_page(self, planted, monkeypatch):
        import time

        import app as APP

        live = A.needs_attention
        monkeypatch.setattr(A, "needs_attention", lambda sources=None: live(sources=[_source]))
        reader_job.run_once(RC._reader(NAME))
        # The viewer's own press (the test client's verified person): C3361 joins another's.
        monkeypatch.setitem(reader_job._REQUESTS, NAME,
                            {"run": "r9", "by": "test-person@example.invalid",
                             "since": time.time(), "done": False})
        client = APP.app.test_client()
        page = client.get("/v2/attention").get_data(as_text=True)
        control = page.split('class="att-recheck')[1].split("</span>")[0]
        assert 'aria-busy="true"' in control and "hx-post" not in control
        # And a press sent anyway (another tab's idle copy) runs nothing: refused by name.
        reads = planted["reads"]
        r = client.post("/v2/attention/recheck", data={"reader": NAME})
        assert r.status_code == 409 and "is already running" in r.get_data(as_text=True)
        assert planted["reads"] == reads

    def test_the_route_answers_at_once_busy_or_refused(self, planted):
        import app as APP
        client = APP.app.test_client()
        r = client.post("/v2/attention/recheck", data={"reader": NAME})
        assert r.status_code == 202, r.get_data(as_text=True)
        body = r.get_data(as_text=True)
        assert 'aria-busy="true"' in body and planted["reads"] == 1
        assert "Content-Security-Policy" in r.headers
        r = client.post("/v2/attention/recheck", data={"reader": NAME})
        assert r.status_code == 409 and "within its minimum spacing" in r.get_data(as_text=True)
        assert planted["reads"] == 1
        r = client.post("/v2/attention/recheck", data={"reader": "no-such-check"})
        assert r.status_code == 409 and "no check named no-such-check" in r.get_data(as_text=True)

    def test_declared_as_a_read_that_changes_nothing(self):
        from modules import route_gates
        assert route_gates.GATES["v2.attention_recheck"].kind == route_gates.NOT_DEVICE
        assert isinstance(I.DECLARED["v2.attention_recheck"], I.Nothing)
        assert I.ANNOUNCERS[RC.ANNOUNCER] == RC.ANNOUNCE_KEYS == ("attention", "job_health")
        # C3241: the job-health source is the one a liveness row's run must move.
        assert "job_health" in A.SOURCE_KEYS["job_health_source"]


# ---------------------------------------------------------------------------
# (4) A read the person did not start is the press's answer, never a refusal (C3361)
# ---------------------------------------------------------------------------

ROW = "job_health:planted.service"


def _client(monkeypatch):
    import app as APP

    live = A.needs_attention
    monkeypatch.setattr(A, "needs_attention", lambda sources=None: live(sources=[_source]))
    return APP.app.test_client()


class TestAReadThePersonDidNotStartIsTheAnswer:
    """The operator's test of item 2 (2026-11-12): "When a read began or finished within the
    spacing, a first press should say "Checked just now (HH:MM): <result>" and update the row's
    age, not read as a refusal. "Not run again…" is only for a person's own repeat press".
    Counted, never timed: each case's reads are counted and its clock is passed in."""

    def test_a_first_press_within_the_spacing_of_a_scheduled_read(self, planted, monkeypatch):
        import time
        reader_job.run_once(RC._reader(NAME))             # the schedule's read
        now = time.time()
        _attempt_at(5, now)
        _rewrite_value_at(5, now)
        got = RC.ask(NAME, "operator@example.com", now=now)
        assert got["ok"] and got["checked"] and not got["started"], got
        assert got["at"] == reader_job._iso(now - 5) and got["read_ok"] is True
        assert got["cause"] == "the scheduled check" and planted["reads"] == 1, "nothing re-read"
        # Drawn so on the row's redraws while it settles, busy only until the list has it.
        at = reader_job._iso(now - 5)
        assert RC.state(NAME, at, now=now) == {"checked": {"at": at}}
        older = RC.state(NAME, reader_job._iso(now - 3600), now=now)
        assert older["busy"] and older["taking"], older
        assert RC.state(NAME, at, now=now + RC.SETTLE_S + 1) is None
        # On the page: "Checked just now (HH:MM): still found", in place, never a refusal.
        client = _client(monkeypatch)
        r = client.post("/v2/attention/recheck", data={"reader": NAME, "row": ROW})
        body = r.get_data(as_text=True)
        assert r.status_code == 200, body
        assert "Checked just now (" in body and "still found." in body
        assert "Not run again" not in body and planted["reads"] == 1
        assert f'id="att-recheck-{ROW}"' in body and "data-live-part" in body

    def test_a_first_press_after_a_read_that_cleared_it_says_so(self, planted, monkeypatch,
                                                                announced):
        import time
        planted["bad"] = False
        reader_job.run_once(RC._reader(NAME))
        now = time.time()
        _attempt_at(5, now)
        client = _client(monkeypatch)
        r = client.post("/v2/attention/recheck", data={"reader": NAME, "row": ROW})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "Checked just now (" in body, body
        assert "no longer found" in body and planted["reads"] == 1
        assert [m["by"] for m in announced].count(RC.ANNOUNCER) == 1, "the list told to redraw"

    def test_a_person_s_own_repeat_press_is_refused_and_another_person_s_is_answered(
            self, planted):
        import time
        assert RC.ask(NAME, "operator@example.com")["started"] and planted["reads"] == 1
        now = time.time()
        again = RC.ask(NAME, "operator@example.com", now=now)
        assert not again["ok"] and again["refused"] == "spacing", again
        other = RC.ask(NAME, "someone@example.com", now=now)
        assert other["ok"] and other["checked"] and planted["reads"] == 1, other
        assert other["cause"] == "checked on request by operator@example.com"

    def test_another_person_s_press_in_flight_is_joined(self, planted, monkeypatch):
        import time
        since = time.time()
        monkeypatch.setitem(reader_job._REQUESTS, NAME,
                            {"run": "abc", "by": "someone@example.com", "since": since,
                             "done": False})
        got = RC.ask(NAME, "operator@example.com")
        assert got["ok"] and got["joined"] and planted["reads"] == 0, got
        assert "someone@example.com" in got["cause"]
        busy = RC.state(NAME)
        assert busy["busy"] and busy["cause"] == got["cause"]

    def test_c3392_a_queued_request_joined_tells_the_list_when_it_is_done(self, planted,
                                                                          monkeypatch,
                                                                          announced):
        """C3392: a run on request no press started (an operation's wake), queued and not yet
        reading, is joined and told: once it is done, the joining press's end is kept and the
        list told to redraw, never left busy until the next redraw."""
        queued = []

        class _Queued(_Inline):
            def start(self):
                queued.append(self)

        monkeypatch.setattr(reader_job, "threading",
                            types.SimpleNamespace(Thread=_Queued, Lock=reader_job.threading.Lock,
                                                  Event=reader_job.threading.Event))
        got = reader_job.request_run(RC._reader(NAME), "an operation's wake")
        assert got["started"] and reader_job.in_progress(NAME) is None and len(queued) == 1
        joined = RC.ask(NAME, "operator@example.com")
        assert joined["ok"] and joined["joined"] and planted["reads"] == 0, joined
        assert RC.state(NAME)["busy"]
        queued[0]._target()                              # the queued run reads, then is done
        assert planted["reads"] == 1
        assert (RC._ENDED.get(NAME) or {}).get("run") == got["run"], RC._ENDED.get(NAME)
        assert RC._ENDED[NAME]["ok"] is True, RC._ENDED[NAME]
        assert [m["by"] for m in announced].count(RC.ANNOUNCER) == 1, "the list told to redraw"

    def test_a_read_in_progress_is_joined_and_busy_until_it_ends(self, planted, monkeypatch,
                                                                 announced):
        seen = {}

        def press():
            seen["got"] = RC.ask(NAME, "operator@example.com")
            seen["during"] = RC.state(NAME)
            client = _client(monkeypatch)
            r = client.post("/v2/attention/recheck", data={"reader": NAME, "row": ROW})
            seen["page"] = (r.status_code, r.get_data(as_text=True))

        planted["during"] = press
        doc = reader_job.run_once(RC._reader(NAME))       # the schedule's, in progress
        got = seen["got"]
        assert got["ok"] and got["joined"] and got["cause"] == "the scheduled check", got
        assert seen["during"]["busy"] and seen["during"]["cause"] == "the scheduled check"
        status, body = seen["page"]
        assert status == 202 and 'aria-busy="true"' in body and "is reading now" in body, body
        assert "Not run again" not in body
        assert planted["reads"] == 1, "joined, never a second read"
        # Its end, told by the run itself: the list asked to redraw once per joining press,
        # and the control idle once the held list has the new reading.
        assert [m["by"] for m in announced].count(RC.ANNOUNCER) == 2
        assert RC._ENDED[NAME]["ok"] is True
        new = doc["last_good"]["value_at"]
        assert RC.state(NAME, new) is None
        assert RC.state(NAME, reader_job._iso(1_000_000_000))["busy"], "not yet in the list"


# ---------------------------------------------------------------------------
# (5) In a real browser: one press, one control (C3360)
# ---------------------------------------------------------------------------

def test_one_press_leaves_one_control_after_its_answer_and_after_the_list_s_redraw(
        planted, monkeypatch):
    """C3360 (the operator's test on the NMAS host, 2026-11-12: "After one press, the row shows
    two Run the check again buttons"). The press's answer replaced the control, and the list's
    next live redraw merged into the row (C2810's merge) took that answer for something the
    page made itself, so it kept it and drew the server's new control beside it. Pressed in a
    real browser: exactly one control in the row once the answer is drawn (busy on itself), and
    exactly one after the list's live redraw (idle, the new reading's age)."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import time

    import app as nmas

    monkeypatch.setattr(A, "SOURCES", (_source,))
    reader_job.run_once(RC._reader(NAME))
    now = time.time()
    _attempt_at(3600, now)
    _rewrite_value_at(3600, now)
    row = "document.querySelector('details.att[data-attention-row=\"job_health:planted.service\"]')"
    controls = f"return {row}.querySelectorAll('.att-recheck').length"
    buttons = f"return {row}.querySelectorAll('.att-recheck button').length"
    idle = f"!!{row}.querySelector('.att-recheck button[hx-post]:not([aria-busy])')"
    with browser.Served(nmas.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url("/v2/"))
            b.wait_for(f"return !!window.htmx && !!{row}", 15)
            b.js(f"{row}.open = true; return 1")
            drawn = (b.js(controls), b.js(buttons))
            b.click('details.att .att-recheck button[hx-post]')
            b.wait_for(f"return !!{row}.querySelector('.att-recheck button[aria-busy=\"true\"]')"
                       " && !document.querySelector('.htmx-request')", 10)
            answered = (b.js(controls), b.js(buttons))
            assert planted["reads"] == 2, "the press ran the check"
            # The list's live redraw, as the run's end announces it (`recheck._done`), with the
            # pointer still on the control it pressed.
            b.js("htmx.trigger(document.body, 'nmas:attention'); return 1")
            b.wait_for(f"return {idle} && !document.querySelector('.htmx-request')", 15)
            redrawn = (b.js(controls), b.js(buttons))
            age = b.js(f"return {row}.querySelector('.att-meta time.stamp')"
                       ".getAttribute('datetime')")
            # The redrawn control is live: the person's own repeat press is answered in place.
            b.click('details.att .att-recheck button[hx-post]')
            b.wait_for(f"return !!{row}.querySelector('.att-recheck .refusal')"
                       " && !document.querySelector('.htmx-request')", 10)
            repeated = (b.js(controls), b.js(buttons),
                        b.js(f"return {row}.querySelector('.att-recheck .refusal').textContent"))
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert drawn == (1, 1), drawn
    assert answered == (1, 1), f"the answer drawn beside the control: {answered}"
    assert redrawn == (1, 1), f"the list's redraw drew a second control: {redrawn}"
    assert reader_job._parse_iso(age) > now - 60, f"the new reading's age: {age}"
    assert repeated[:2] == (1, 1) and "within its minimum spacing" in repeated[2], repeated
    assert planted["reads"] == 2, "the repeat ran nothing"


# ---------------------------------------------------------------------------
# (6) In a real browser: the control never moves when its own answer appears (C3401)
# ---------------------------------------------------------------------------

#: Two reads of the button's box this far apart agree when the page has settled; a box still
#: moving at BOX_SETTLE_BOUND_S fails. The same step and bound as the reader's place
#: (tests/browser.py PLACE_STEP_S, PLACE_SETTLE_BOUND_S, measured there).
BOX_STEP_S = 0.1
BOX_SETTLE_BOUND_S = 0.5
#: Two boxes are the same place within this many CSS pixels: below any move a person sees.
BOX_SAME_PX = 0.5


def _settled_box(b, row: str) -> tuple:
    """The row's Run the check again button's box on the page (x, y with the reader's place
    added, width, height), with the list's summary line's height, read once htmx has no request
    in flight, the reader's place has settled (`Browser.settled_place`) and two reads
    BOX_STEP_S apart agree."""
    import time

    b.wait_for("return !document.querySelector('.htmx-request')", 10)
    box = (f"var r = {row}.querySelector('.att-recheck > button').getBoundingClientRect(),"
           " s = document.querySelector('.att-summary').getBoundingClientRect();"
           " return [r.x + window.scrollX, r.y + window.scrollY, r.width, r.height, s.height]")
    place = b.settled_place()
    reads = [b.js(box)]
    deadline = time.monotonic() + BOX_SETTLE_BOUND_S
    while True:
        time.sleep(BOX_STEP_S)
        reads.append(b.js(box))
        if reads[-1] == reads[-2]:
            assert b.settled_place() == place, "the reader's place moved while the box was read"
            return tuple(reads[-1])
        if time.monotonic() > deadline:
            raise AssertionError(f"the button's box did not settle within "
                                 f"{BOX_SETTLE_BOUND_S} s: {reads}")


@pytest.mark.parametrize("width", [1280, 390])
def test_the_button_never_moves_when_its_own_answer_appears(planted, monkeypatch, width):
    """C3401 (the operator's test, 2026-11-13: "the message pushes the button onto a new line.
    The button never moves: draw the message below it"; docs/UI_RULES.md, "No control moves
    when its own result appears"). Pressed in a real browser at 1280 wide and at a phone's 390:
    the button's box (x, y, width, height) is the same before a first press, at its busy answer,
    after the list's redraw ("read just now"), and after a repeat press whose refusal is drawn;
    the refusal is drawn below the button, never beside it."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why}); the tests above still run")
    import time

    import app as nmas

    monkeypatch.setattr(A, "SOURCES", (_source,))
    reader_job.run_once(RC._reader(NAME))
    now = time.time()
    _attempt_at(3600, now)
    _rewrite_value_at(3600, now)
    row = "document.querySelector('details.att[data-attention-row=\"job_health:planted.service\"]')"
    idle = f"!!{row}.querySelector('.att-recheck button[hx-post]:not([aria-busy])')"
    # A phone's width is a frame that wide, the page and its presses inside it: geckodriver will
    # not make a window narrower than 500 px (measured here, 2026-11-12: a 390 window, at either
    # pixel ratio, drew 500 wide), and the strict policy's frame-ancestors is opened to 'self'
    # for this test's frame alone (as tests/test_device_capture_v2.py does).
    phone = width < 500
    if phone:
        from modules import csp
        monkeypatch.setattr(csp, "STRICT_POLICY", csp.STRICT_POLICY.replace(
            "frame-ancestors 'none'", "frame-ancestors 'self'"))
    with browser.Served(nmas.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect",
                    {"width": 1280, "height": 900})
            b.go(srv.url("/v2/"))
            b.wait_for(f"return !!window.htmx && !!{row}", 15)
            if phone:
                b.js(f"var f = document.createElement('iframe'); f.width = '{width}';"
                     " f.height = '800'; f.style.position = 'fixed'; f.style.left = '0';"
                     " f.style.top = '0'; f.style.border = '0'; f.style.zIndex = '9999';"
                     " f.src = location.origin + '/v2/'; document.body.appendChild(f); return 1")
                b.wait_for("var f = document.querySelector('iframe'); return f &&"
                           " f.contentWindow.htmx && f.contentDocument.querySelector("
                           "'details.att[data-attention-row=\"job_health:planted.service\"]')",
                           15)
                b._call("POST", f"/session/{b.session}/frame", {"id": 0})
                b.wait_for(f"return !!window.htmx && !!{row}", 15)
            inner = b.js("return window.innerWidth")
            b.js(f"{row}.open = true; return 1")
            boxes = {"before": _settled_box(b, row)}
            b.click('details.att .att-recheck button[hx-post]')
            b.wait_for(f"return !!{row}.querySelector('.att-recheck button[aria-busy=\"true\"]')",
                       10)
            boxes["busy answer"] = _settled_box(b, row)
            b.js("htmx.trigger(document.body, 'nmas:attention'); return 1")
            b.wait_for(f"return {idle}", 15)
            boxes["redrawn"] = _settled_box(b, row)
            b.click('details.att .att-recheck button[hx-post]')
            b.wait_for(f"return !!{row}.querySelector('.att-recheck .refusal')", 10)
            boxes["repeat refused"] = _settled_box(b, row)
            said = b.js(
                f"var m = {row}.querySelector('.att-recheck .refusal').getBoundingClientRect(),"
                f" k = {row}.querySelector('.att-recheck > button').getBoundingClientRect();"
                " return [m.top - k.bottom, m.width, m.height,"
                f" {row}.querySelector('.att-recheck .refusal').textContent]")
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
    assert abs(inner - width) <= 20, f"the window drew {inner} px wide, not about {width}"
    assert planted["reads"] == 2, "one press ran the check, the repeat ran nothing"
    assert "within its minimum spacing" in said[3], said
    assert said[1] > 0 and said[2] > 0, f"the refusal is drawn: {said}"
    # The box with the list's summary line's height taken out of its y: that line, above every
    # row, loses "the oldest 1 h ago" once the planted source reads afresh, and at a phone's
    # width it is a line shorter, so the whole list rises with it (measured here, 2026-11-12:
    # 37.7 px to 18.85 px, the row 18.85 px higher). The list moving under the summary is the
    # list's, not the control's; anything else that moves the button fails. Equal within
    # BOX_SAME_PX: the subtraction leaves float noise (measured 3e-5 px), a move is a pixel.
    held = {k: (x, y - s, w, h) for k, (x, y, w, h, s) in boxes.items()}
    first = held["before"]
    moved = {k: (v, boxes[k]) for k, v in held.items()
             if any(abs(a - z) > BOX_SAME_PX for a, z in zip(v, first))}
    assert not moved, f"the button moved from {first} (summary {boxes['before'][4]}): {moved}"
    assert said[0] >= 0, f"the refusal is drawn below the button, not beside it: {said}"


class TestABackoffThePersonDidNotStart:
    """C3391: "Not run again" is for a person's own repeat press (the operator, C3361); a first
    press while the check waits on a backoff the schedule's read started is drawn as that read
    and its next try, never as a refusal. The person's own read's backoff still says "Not run
    again". Counted, never timed: the clock is passed in."""

    def _press(self, monkeypatch):
        client = _client(monkeypatch)
        r = client.post("/v2/attention/recheck", data={"reader": NAME, "row": ROW})
        return r.get_data(as_text=True)

    def test_the_schedule_s_backoff_is_drawn_as_its_read(self, planted, monkeypatch):
        import time
        reader_job.run_once(RC._reader(NAME))             # the schedule's read
        now = time.time()
        _attempt_at(20, now, retry={"in_seconds": 60, "why": "nothing answered"})
        got = RC.ask(NAME, "operator@example.com", now=now)
        assert got["refused"] == "backoff" and got["operands"]["own"] is False, got
        body = self._press(monkeypatch)
        assert "Checked " in body and "nothing answering" in body, body
        assert "Not run again" not in body and planted["reads"] == 1

    def test_the_person_s_own_backoff_is_not_run_again(self, planted, monkeypatch):
        import time
        reader_job.run_once(RC._reader(NAME))
        now = time.time()
        _attempt_at(20, now, retry={"in_seconds": 60, "why": "nothing answered"})
        # The person the page's press is (tests/conftest.py), whose own read it was.
        from tests.conftest import TEST_PERSON
        _attempt_by("request", TEST_PERSON)
        got = RC.ask(NAME, TEST_PERSON, now=now)
        assert got["refused"] == "backoff" and got["operands"]["own"] is True, got
        body = self._press(monkeypatch)
        assert "Not run again:" in body and "a press does not jump it" in body, body
        assert planted["reads"] == 1, "the press read nothing again"
