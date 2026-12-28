"""C539 (the operator, 2026-10-06, bucket A): a Needs attention row must not outlive the
operation that resolved it.

A baseline was taken and "No stored baseline can be re-applied" stood until the baseline
reader's next 300 s cycle; another person seeing it could take a second baseline. Three parts:

1. Every operation that resolves a cause re-reads, AT ONCE, the reader that reports it
   (`modules/reader_wakes.py`): the table covers every registered reader (woken by named keys,
   or a stated reason nothing Mercury does changes its answer); one test per (operation,
   reader) pair the operator named, through the operation's OWN declaration (a route's
   `invalidation.DECLARED` keys, a job's `ANNOUNCERS` keys); the mechanism (a declared route
   that answered, and a job's announcement, wake; a refusal wakes nothing; a reader not
   running here is not asked; a run in progress is followed by one more, since it may have
   read before the write); no loop (no reader's own announcement wakes a reader). And C542,
   which a wake mid-rotation would have made worse: a held device's "persistence not
   attempted" is the moment between rotate and persist, never a row.
2. A Save All that would repeat the baseline just taken says so, with when and by whom.
3. Every Needs attention row carries the age of its reading.
"""

import os
import subprocess

import pytest

from modules import invalidation as I
from modules import reader_job, reader_wakes as W


def _registered():
    import modules.readers  # noqa: F401  (registers every reader)
    for name in os.listdir(os.path.join(os.path.dirname(os.path.dirname(__file__)), "modules",
                                        "readers")):
        if name.endswith(".py") and name != "__init__.py":
            __import__(f"modules.readers.{name[:-3]}")
    return {r.name: r for r in reader_job.readers()}


class TestTheTable:
    def test_every_registered_reader_is_woken_or_says_why_not(self):
        readers = _registered()
        assert len(readers) >= 16, sorted(readers)   # the floor; 16 since freshness retired
        assert set(W.WOKEN_BY) | set(W.NOT_WOKEN) == set(readers), (
            "a reader missing from the table, or a name no reader has: "
            f"{sorted(set(readers) ^ (set(W.WOKEN_BY) | set(W.NOT_WOKEN)))}")
        assert not set(W.WOKEN_BY) & set(W.NOT_WOKEN)

    def test_every_wake_key_is_a_key_an_operation_sends(self):
        sent = {k for keys in I.DECLARED.values() if isinstance(keys, tuple) for k in keys}
        sent |= {k for keys in I.ANNOUNCERS.values() for k in keys}
        for reader, keys in W.WOKEN_BY.items():
            assert keys and set(keys) <= set(I.VOCABULARY), reader
            assert set(keys) <= sent, (reader, sorted(set(keys) - sent))

    def test_no_reader_s_own_announcement_wakes_a_reader(self, monkeypatch):
        """No loop. Readers DO announce keys the table holds (measured: baseline-usability
        announces `baselines`, which wakes it), so the guard is who announces: a reader's
        announcement, made the way every reader makes it, wakes nothing."""
        announced = {k for r in _registered().values() for k in r.invalidates}
        woken = {k for keys in W.WOKEN_BY.values() for k in keys}
        assert announced & woken, "the case the guard exists for is real"
        woke = []
        monkeypatch.setattr(W, "wake", lambda keys, by: woke.append(by))
        monkeypatch.setattr(I, "_emitter", lambda event, msg: None)
        reader_job.announce_via_page(["baselines"], "baseline-usability", True)
        assert woke == []


def _keys_of(operation):
    if operation in I.ANNOUNCERS:
        return I.ANNOUNCERS[operation]
    keys = I.DECLARED[operation]
    assert isinstance(keys, tuple), f"{operation} declares Nothing: it can wake no reader"
    return keys


#: The operator's pairs (2026-10-06) and the survey's: the operation by its own declaration
#: (an endpoint, or a job's announcer), and the reader whose answer it changes.
PAIRS = [
    ("save", "baseline-usability"),                        # Save earns a baseline (today's
    #                                                        golden.capture_apply until P7-27)
    ("capture-record", "baseline-usability"),               # Capture's record job (C3082)
    ("rotation", "job-health"),                            # a rotation job's announcement
    ("rotation", "credential-health"),
    ("rotation", "baseline-usability"),
    ("onboard_v2.verify", "job-health"),                   # onboarding: break-glass, rotation
    #                                                        (today's onboard.verify until 7.8)
    ("onboard_v2.verify", "credential-health"),
    ("breakglass.export", "job-health"),                   # the record current again (C536)
    ("v2.credentials_intact", "job-health"),
    ("v2.credentials_drill", "job-health"),
    ("device_v2.persist_confirm", "job-health"),           # the save record (today's
                                                           # persist.apply left, P7-24)
    ("attention.acknowledge", "grafana-alerts"),           # the band re-read (C533)
    ("restarts.planned", "restarts"),
    ("netbox_v2.confirm", "netbox-secrets"),               # today's import route until 7.8
    ("settings_v2.install_save", "integrations"),          # today's /settings until 7.8
    ("settings_v2.group_save", "integrations"),
    ("deploy-job", "adjacencies"),                         # a deploy's intent and goldens
    ("deploy-job", "baseline-usability"),
    # C1344: what NetBox lacks of each committed golden, re-read when NetBox or a golden moves.
    ("netbox-job", "netbox-lag"),                          # an import's end
    ("onboard_v2.verify", "netbox-lag"),                   # Verify's NetBox record
    ("adopt", "netbox-lag"),
    ("deploy-job", "netbox-lag"),                          # a deploy's golden commit
    ("save", "netbox-lag"),
]


@pytest.mark.parametrize("operation, reader", PAIRS, ids=[f"{o}->{r}" for o, r in PAIRS])
def test_the_operation_wakes_the_reader_that_reports_it(operation, reader):
    assert reader in W.readers_for(_keys_of(operation)), (operation, _keys_of(operation))


class TestTheMechanism:
    @pytest.fixture
    def asked(self, monkeypatch):
        _registered()
        got = []
        monkeypatch.setattr(reader_job, "running", lambda name: name != "remote-publication")
        monkeypatch.setattr(reader_job, "request_run",
                            lambda reader, by, **kw: got.append((reader.name, by, kw["kind"]))
                            or {"started": True, "run": "r"})
        # The overnight item 9 (2026-11-12): a wake runs its reader at its burst's end, after
        # the debounce; here the burst ends at once (tests/test_recheck.py counts the burst).
        monkeypatch.setattr(W, "_schedule", lambda seconds, fn: fn())
        monkeypatch.setattr(W, "_BURSTS", {})
        return got

    def test_a_wake_asks_each_reader_running_here_and_no_other(self, asked):
        woke = W.wake(("goldens",), "capture-record")
        assert "remote-publication" not in woke, "not running in this process: not asked"
        # freshness retired; the lab's reader left (C663); NetBox against the goldens (C1344);
        # the drained reader, whose management path is read from the goldens (C3166); board R's
        # read-account-coverage, which reads what each golden holds of the read-only account;
        # Activity's bars (the UX fork's 12b), which count the timeline a golden joins; and
        # intent-departs (C1822), whose departures are each golden's measurement; and
        # coverage-fleet (C3166), whose grid reads what each golden configures; and
        # device-overview (C3166), whose Overview draws the saved config and compares it; and
        # device-folds (C3166), whose Performance checks read the model and subscriptions in it;
        # and history-newest (C3166), History's timeline as it opens, which a golden joins
        assert set(woke) == {"baseline-usability", "netbox-lag", "drained",
                             "read-account-coverage", "activity-days", "intent-departs",
                             "coverage-fleet", "device-overview", "device-folds",
                             "history-newest"}
        assert {(n, k) for n, _b, k in asked} == {(n, "after_operation") for n in woke}
        assert {b for _n, b, _k in asked} == {"capture-record"}

    def test_a_reader_that_signs_in_waits_for_the_devices_held(self, asked, monkeypatch):
        """C1513: a commit while a deploy holds a device woke the readers that open their own
        sessions. They read once the last hold is released; the others read at once."""
        from modules.nsot import device_ops
        held, timers = [{"device": "edge1"}], []
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: list(held))
        monkeypatch.setattr(W, "_schedule", lambda seconds, fn: timers.append((seconds, fn)))
        assert {"rip", "endpoints"} <= set(W.wake(("intent",), "commit"))
        now, timers[:] = list(timers), []
        for _s, end in now:
            end()
        names = {n for n, _b, _k in asked}
        assert names and not names & set(W.SIGNS_IN) and len(timers) == len(W.SIGNS_IN)
        assert {s for s, _fn in timers} == {W.HOLD_POLL_S}
        W.wake(("inventory",), "import")                    # joins the burst still open
        held.clear()
        for _s, end in timers[:2]:
            end()
        late = {n: b for n, b, _k in asked if n in W.SIGNS_IN}
        assert late == {n: "commit and import" for n in W.SIGNS_IN}, asked

    @pytest.mark.parametrize("why", ["past the bound", "unreadable", "no timer"])
    def test_it_never_waits_for_ever(self, asked, monkeypatch, why):
        from modules.nsot import device_ops
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: [{"device": "edge1"}])
        since, put_off = None, []
        monkeypatch.setattr(W, "_clock", lambda: 1000.0)
        monkeypatch.setattr(W, "_schedule", lambda seconds, fn: put_off.append(seconds))
        if why == "past the bound":
            since = 1000.0 - W.HOLD_BOUND_S
            W._BURSTS["rip"] = ["commit"]
            W._fire("rip", since + 1)
            assert put_off == [W.HOLD_POLL_S] and asked == [], "within it, it waits"
            put_off.clear()
        if why == "unreadable":
            monkeypatch.setattr(device_ops, "held_anywhere", lambda: 1 / 0)
        if why == "no timer":
            monkeypatch.setattr(W, "_schedule", lambda seconds, fn: 1 / 0)
        W._BURSTS["rip"] = ["commit"]
        W._fire("rip", since)
        assert asked == [("rip", "commit", "after_operation")] and W.pending() == {}
        assert put_off == []

    @pytest.mark.parametrize("how", ["reading", "asked for"])
    def test_a_woken_one_waits_while_another_signs_in_then_looks_at_the_holds(
            self, asked, monkeypatch, how):
        """Waiting for its turn after the look, it would read beside a deploy that took its
        device meanwhile."""
        from modules.nsot import device_ops
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: [])
        put_off = []
        monkeypatch.setattr(W, "_schedule", lambda seconds, fn: put_off.append(fn))
        other = {"on": how == "asked for"}
        monkeypatch.setattr(reader_job, "request_in_flight",
                            lambda n: {"run": "x"} if other["on"] and n == "endpoints" else None)
        W._BURSTS["rip"] = ["commit"]
        if how == "reading":
            with W.sign_in_turn("endpoints"):
                W._fire("rip")
        else:
            W._fire("rip")
        assert asked == [] and len(put_off) == 1
        other["on"] = False
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: [{"device": "edge1"}])
        put_off.pop()()
        assert asked == [] and len(put_off) == 1, "a hold taken meanwhile is seen"
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: [])
        put_off.pop()()
        assert asked == [("rip", "commit", "after_operation")]

    def test_the_readers_that_sign_in_are_named(self):
        """By parsing: every reader module that opens a session to a device, and no other."""
        import ast
        folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), "modules", "readers")
        opens = set()
        for name in os.listdir(folder):
            if name.endswith(".py"):
                with open(os.path.join(folder, name), encoding="utf-8") as fh:
                    tree = ast.parse(fh.read())
                if any(isinstance(n, ast.ImportFrom) and n.module == "modules.connection"
                       and any(a.name == "open_ssh" for a in n.names) for n in ast.walk(tree)):
                    opens.add(name[:-3].replace("_", "-"))
        assert opens == set(W.SIGNS_IN)

    def test_a_run_in_progress_is_followed_by_one_more(self, monkeypatch):
        reader = _registered()["job-health"]
        asked, in_flight = [], [{"run": "x"}, {"run": "x"}, None]
        monkeypatch.setattr(reader_job, "request_in_flight", lambda name: in_flight.pop(0))
        monkeypatch.setattr(reader_job, "request_run",
                            lambda r, by, **kw: asked.append(by) or {"started": True})
        slept = []
        W._after(reader, "rotation", sleep=slept.append, clock=lambda: 0.0,
                 spawn=lambda go: go())
        assert slept == [0.5, 0.5] and asked == ["rotation"], (slept, asked)

    def test_a_job_s_announcement_wakes(self, monkeypatch):
        woke = []
        monkeypatch.setattr(W, "wake", lambda keys, by: woke.append((tuple(keys), by)))
        monkeypatch.setattr(I, "_emitter", lambda event, msg: None)
        I.announce(["rotation"], "rotation")
        assert woke == [(("rotation",), "rotation")]

    def test_a_declared_route_that_answered_wakes_and_a_refusal_does_not(self, monkeypatch):
        from flask import Flask
        app = Flask("t")

        @app.route("/x", methods=["POST"], endpoint="device_v2.persist_confirm")
        def x():
            from flask import request
            return ("refused", 400) if request.args.get("no") else ("ok", 200)

        I.install(app)
        woke = []
        monkeypatch.setattr(W, "wake", lambda keys, by: woke.append((tuple(keys), by)))
        client = app.test_client()
        assert client.post("/x").status_code == 200
        assert woke == [(I.DECLARED["device_v2.persist_confirm"], "device_v2.persist_confirm")]
        client.post("/x?no=1")
        assert len(woke) == 1, "a refusal changed nothing, so it wakes nothing"


class TestReadersThatSignInTakeTurns:
    """C1513: two readers signing in to every device in the same seconds timed out the sign-in
    of the device the rest are reached through, in 35% of such runs against 8% alone."""

    def _run(self, tmp_path, monkeypatch, names, first_holds=None):
        """Each name's run started on its own thread; the most reads seen inside at once."""
        import threading
        import time
        from modules import reader_job as J
        monkeypatch.setattr(J, "store_path", lambda n: str(tmp_path / f"{n}.json"))
        inside, most, mu, meet = [], [], threading.Lock(), threading.Event()

        def read(name):
            def _read():
                with mu:
                    inside.append(name)
                    most.append(len(inside))
                    if len(inside) > 1:
                        meet.set()
                meet.wait(first_holds or 0.3)
                with mu:
                    inside.remove(name)
                return {"read": name}
            return _read
        readers = [J.Reader(name=n, what="w", endpoints=("e",), interval_seconds=300,
                            interval_basis="b", invalidates=(), read=read(n))
                   for n in names]
        threads = [threading.Thread(target=J.run_once, args=(r,)) for r in readers]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        assert len(most) == len(names), most
        assert all(J.read_cached(n)["doc"]["last_good"]["value"] == {"read": n} for n in names)
        return max(most)

    def test_two_that_sign_in_never_read_at_once(self, tmp_path, monkeypatch):
        assert len(W.SIGNS_IN) >= 2
        assert self._run(tmp_path, monkeypatch, W.SIGNS_IN) == 1

    def test_one_that_signs_in_to_nothing_waits_for_nobody(self, tmp_path, monkeypatch):
        """The control: beside a reader that signs in, another reader reads at once."""
        assert self._run(tmp_path, monkeypatch, (W.SIGNS_IN[0], "dhcp"), first_holds=20) == 2

    def test_a_read_that_hangs_delays_the_next_and_never_stops_it(self, tmp_path, monkeypatch):
        monkeypatch.setattr(W, "TURN_BOUND_S", 0.05)
        assert self._run(tmp_path, monkeypatch, W.SIGNS_IN, first_holds=20) == 2

    def test_a_read_that_raises_gives_its_turn_back(self):
        with pytest.raises(RuntimeError, match="planted"):
            with W.sign_in_turn(W.SIGNS_IN[0]):
                raise RuntimeError("planted")
        assert W._TURN.acquire(blocking=False)                               # noqa: SLF001
        W._TURN.release()                                                    # noqa: SLF001


class _Stop:
    """The scheduler's stop event, its waits counted on a clock of its own (`W._clock`)."""

    def __init__(self, stop_after=None):
        self.now, self.waits, self.stop_after = 1000.0, [], stop_after

    def is_set(self):
        return self.stop_after is not None and len(self.waits) >= self.stop_after

    def wait(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


class TestAScheduledRunWaitsForTheHolds:
    """C1513's last part: the readers' own schedule signed in to devices beside an operation
    holding one (only a woken run waited for the holds)."""

    def test_one_that_signs_in_waits_while_a_device_is_held(self, monkeypatch):
        from modules.nsot import device_ops
        looks = [[{"device": "edge1"}], [{"device": "edge1"}], []]
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: looks.pop(0))
        stop = _Stop()
        assert W.wait_for_holds("rip", stop, clock=lambda: stop.now) == 2 * W.HOLD_POLL_S
        assert stop.waits == [W.HOLD_POLL_S] * 2 and looks == []

    def test_one_that_signs_in_to_nothing_never_asks(self, monkeypatch):
        from modules.nsot import device_ops
        asked = []
        monkeypatch.setattr(device_ops, "held_anywhere",
                            lambda: asked.append(1) or [{"device": "edge1"}])
        stop = _Stop()
        assert W.wait_for_holds("dhcp", stop, clock=lambda: stop.now) == 0.0
        assert asked == [] and stop.waits == [], "a reader that opens no session asks nothing"

    @pytest.mark.parametrize("why", ["past the bound", "unreadable", "stopped"])
    def test_it_never_waits_for_ever(self, monkeypatch, why):
        from modules.nsot import device_ops
        monkeypatch.setattr(device_ops, "held_anywhere", lambda: [{"device": "edge1"}])
        stop = _Stop(stop_after=3 if why == "stopped" else None)
        if why == "unreadable":
            monkeypatch.setattr(device_ops, "held_anywhere", lambda: 1 / 0)
        waited = W.wait_for_holds("endpoints", stop, clock=lambda: stop.now)
        expected = {"past the bound": W.HOLD_BOUND_S, "unreadable": 0.0,
                    "stopped": 3 * W.HOLD_POLL_S}[why]
        assert waited == expected and len(stop.waits) == int(expected / W.HOLD_POLL_S)

    def test_the_scheduler_reads_after_the_hold_is_released(self, tmp_path, monkeypatch):
        """Through `reader_job._loop`: the read comes after the last look found nothing held,
        and a stop during the wait reads nothing."""
        from modules.nsot import device_ops
        monkeypatch.setattr(reader_job, "store_path", lambda n: str(tmp_path / f"{n}.json"))
        seen = []
        looks = [[{"device": "edge1"}], []]

        def held():
            seen.append("look")
            return looks.pop(0)
        monkeypatch.setattr(device_ops, "held_anywhere", held)

        def read():
            seen.append("read")
            return {"read": True}
        r = reader_job.Reader(name="rip", what="w", endpoints=("e",), interval_seconds=300,
                              interval_basis="b", invalidates=(), read=read)
        stop = _Stop()
        stop.is_set = lambda: 300 in stop.waits              # ends after the one run's wait
        reader_job._loop(r, announce=False, stop=stop)
        assert seen == ["look", "look", "read"] and stop.waits == [W.HOLD_POLL_S, 300]
        seen.clear()
        looks[:] = [[{"device": "edge1"}]] * 5
        late = _Stop(stop_after=1)
        reader_job._loop(r, announce=False, stop=late)
        assert "read" not in seen and late.waits == [W.HOLD_POLL_S]


class TestARotationMidJobRaisesNoRow:
    """C542: `rotation_rows` read the record regardless of the hold; a read between rotate and
    persist (one hold, seconds apart) drew "persistence NOT ATTEMPTED" Critical."""

    def _rows(self, held):
        from modules import job_health
        from modules.nsot import credential_rotation as cr
        rec = [{"device": "s1", "state": cr.ROTATED_PENDING_PERSIST, "at": "2026-10-06T19:00:00Z"}]
        return job_health.rotation_rows(records=rec, known=({"s1"}, ""), held=held)

    def test_held_it_is_the_moment_between_rotate_and_persist(self):
        assert self._rows({"S1"}) == []

    def test_released_it_is_a_state_left_behind(self):
        (row,) = self._rows(set())
        assert row["state"] == "not_safe_to_reboot"


# ---------------------------------------------------------------------------
# (2) A Save All that would repeat the baseline just taken says so.
# ---------------------------------------------------------------------------

def _entry(name, changed=False):
    return {"device": name, "read": True, "changed": changed, "capture_hash": "h",
            "diff": [], "intent": {"state": "match"}, "platform": "cisco_ios"}


REPEATS = {"tag": "baseline/20261006T200000Z", "at": "2026-10-06T20:00:00+00:00",
           "actor": "operator@example.com"}


class TestTheRepeatIsSaid:
    def _what_not(self, entries, repeats=REPEATS, fleet=True):
        from modules.preview_confirm import capture_preview
        out = capture_preview(entries, fleet=fleet, inventory=[], repeats=repeats,
                              confirm={"may": True, "kind": "person",
                                       "statement": "You are confirming as operator@example.com."})
        return out["what_not"]["items"] if isinstance(out.get("what_not"), dict) \
            else out.get("what_not") or []

    def test_every_device_unchanged_since_the_baseline(self):
        items = self._what_not([_entry("r1"), _entry("s1")])
        first = items[0]
        assert first["kind"] == "repeats" and first["target"] == "this fleet snapshot"
        assert "by operator@example.com (baseline/20261006T200000Z)" in first["text"]
        assert "another Save all configs would record the same state" in first["text"]

    @pytest.mark.parametrize("entries, repeats, fleet", [
        ([_entry("r1"), _entry("s1", changed=True)], REPEATS, True),   # something changed
        ([_entry("r1"), dict(_entry("s1"), read=False)], REPEATS, True),  # one not read
        ([_entry("r1")], None, True),                                  # no current baseline
        ([_entry("r1")], REPEATS, False),                              # one device's capture
    ])
    def test_not_said_otherwise(self, entries, repeats, fleet):
        assert not any(i.get("kind") == "repeats"
                       for i in self._what_not(entries, repeats, fleet))

    def test_the_age_words(self):
        from modules.preview_confirm import _repeats_words
        import datetime as dt
        at = dt.datetime(2026, 10, 6, 20, 0, tzinfo=dt.timezone.utc).timestamp()
        assert "taken 2 min ago by" in _repeats_words(REPEATS, now=at + 150)

    def test_the_current_baseline_by_its_golden_tree(self, tmp_path, monkeypatch):
        """A real repository: the tag's golden tree is HEAD's until a golden commit moves it."""
        import routes.golden as G
        from modules.nsot import repo as R
        repo = str(tmp_path)
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")

        def git(*a):
            subprocess.run(["git", "-C", repo, *a], check=True, env=env, capture_output=True)
        os.makedirs(os.path.join(repo, "golden"))
        open(os.path.join(repo, "golden", "r1.cfg"), "w").write("hostname r1\n")
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "golden: Save All\n\nActor: operator@example.com")
        sha = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True,
                             text=True, check=True).stdout.strip()
        monkeypatch.setattr(R, "list_baselines", lambda r: [
            {"tag": "baseline/x", "commit": sha, "created": "2026-10-06T20:00:00+00:00",
             "decision": "earned", "withdrawn": None, "deleted": False}])
        got = G.last_baseline_if_current(repo)
        assert got == {"tag": "baseline/x", "at": "2026-10-06T20:00:00+00:00",
                       "actor": "operator@example.com"}
        open(os.path.join(repo, "golden", "r1.cfg"), "w").write("hostname r1\nlldp run\n")
        git("commit", "-qam", "golden: r1")
        assert G.last_baseline_if_current(repo) is None, "a golden committed since"

    def test_a_denied_or_withdrawn_baseline_is_never_taken(self, monkeypatch):
        import routes.golden as G
        from modules.nsot import repo as R
        monkeypatch.setattr(R, "list_baselines", lambda r: [
            {"tag": "baseline/d", "commit": "x", "decision": "denied"},
            {"tag": "baseline/w", "commit": "y", "decision": "earned", "withdrawn": {"why": "w"}}])
        assert G.last_baseline_if_current("/nonexistent") is None


# ---------------------------------------------------------------------------
# (3) Every Needs attention row carries the age of its reading.
# ---------------------------------------------------------------------------

class TestEveryRowHasItsReading:
    def test_a_row_without_one_takes_its_source_s_value_time(self):
        from modules import attention as A

        def src():
            return A.source_result("baseline", "Baselines", read_at=2_000_000_000.0, took_ms=1,
                                   value_at=1_999_999_700.0, checked="one stored read", rows=[
                                       A.row(source="baseline", kind="unusable", key="k",
                                             what="No stored baseline can be re-applied",
                                             cause="all predate a rotation",
                                             action={"label": "Take a current baseline"},
                                             level="warning")])
        out = A.needs_attention(sources=[src])
        (r,) = [r for r in out["rows"] if r["source"] == "baseline"]
        assert r["read_at"] == A._iso(1_999_999_700.0), "the value's time, not the request's"

    def test_the_row_draws_its_age(self):
        page = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "v2",
                                 "_attention.html"), encoding="utf-8").read()
        meta = page.split('class="att-meta"')[1].split("</p>")[0]
        assert "read {{ stamp(r.read_at" in meta and "r.read_at[11:16]" not in meta


def test_a_burst_s_end_is_a_daemon_timer_that_calls_it():
    """The real schedule every other test replaces (`_schedule`): a burst's end runs its
    function on a daemon thread named for it, so a wake never holds the request that made it
    and never keeps the process alive at exit."""
    import threading

    assert W._schedule is W._timer
    called = threading.Event()
    seen = {}

    def end():
        me = threading.current_thread()
        seen.update(daemon=me.daemon, name=me.name, main=me is threading.main_thread())
        called.set()

    W._timer(0, end)
    assert called.wait(10), "the timer never called its function"
    assert seen == {"daemon": True, "name": "reader-wake", "main": False}
