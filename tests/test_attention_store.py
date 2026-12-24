"""Needs attention held in the background (C3166, slice 1; modules/attention_store.py).

The operator's rule (2026-11-12): no page load or badge poll waits on a computation; each
source refreshes on its own cadence; an event recomputes only the sources it touches,
debounced, so a heal's step announcements cause ONE recompute; a fix made through Mercury still
clears its row within seconds; the badge is pushed over the page's live connection.

Counted, never timed: every planted source counts its own computations (a path independent of
the store's own counter), and the store's clock is the test's. C1262's properties (a burst of
tabs, each network its own, each caller its own copy) are tests/test_attention_shared.py's.
"""

import os

import pytest

from modules import attention as A
from modules import attention_store as S
from modules import invalidation as I

T0 = 1_790_000_000.0


class World:
    """Planted sources, each named as a real source (so its declared keys are the product's,
    `attention.SOURCE_KEYS`), each counting its own computations and drawing the rows its
    state names; the store's clock, the network, its repository head, and what was pushed."""

    def __init__(self):
        self.now = T0
        self.calls = {}
        self.rows = {}
        self.raises = {}
        self.head = "h1"
        self.pushed, self.announced = [], []

    def source(self, name, source="drift", label="Drift"):
        def fn():
            self.calls[name] = self.calls.get(name, 0) + 1
            if self.raises.get(name):
                raise RuntimeError(self.raises[name])
            return A.source_result(source, label, read_at=self.now, took_ms=0,
                                   rows=list(self.rows.get(name) or []),
                                   checked=f"{label}: computation {self.calls[name]}")
        fn.__name__ = name
        return fn

    def n(self, name):
        return self.calls.get(name, 0)


NAMES = ("drift_source", "deploy_source", "baseline_source", "job_health_source",
         "records_source", "approvals_source", "template_behind_source")
LABELS = {"drift_source": ("drift", "Drift"), "deploy_source": ("deploys", "Deploys"),
          "baseline_source": ("baseline", "Baseline"),
          "job_health_source": ("job_health", "Job health"),
          "records_source": ("records", "Records"), "approvals_source": ("approvals", "Approvals"),
          "template_behind_source": ("templates", "Templates behind the shipped version")}


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setattr(A, "SOURCES", tuple(w.source(n, *LABELS[n]) for n in NAMES))
    monkeypatch.setattr(S, "COMPUTE_ON_READ", False)
    monkeypatch.setattr(S, "_clock", lambda: w.now)
    monkeypatch.setattr(S, "_network", lambda: "Lab")
    monkeypatch.setattr(S, "_current", lambda: "Lab")
    monkeypatch.setattr(S, "_head", lambda name: w.head)
    monkeypatch.setattr(S, "_exists", lambda name: name == "Lab")
    monkeypatch.setattr(S, "_room_emit", lambda event, msg, room: w.pushed.append((room, msg)))
    monkeypatch.setattr(I, "_emitter", lambda event, msg: w.announced.append(msg))
    S.clear()
    S.step()                           # the first value: every source once
    S.step()                           # the head read once (it is due at once)
    yield w
    S.clear()


def _row(key, **kw):
    return A.row(source="approvals", kind="pending", key=key, level="warning",
                 what="An approval is waiting", cause="a test's approval",
                 action={"label": "Review the approval"}, **kw)


def _ids(page):
    return [r["id"] for r in page["rows"]]


class TestOneRecomputePerBurst:
    def test_a_heals_step_announcements_are_one_recompute(self, world):
        """A heal announces each step (its running card's `device_progress`, the In progress
        chip's `in_progress`) and, at its end, what a deploy changes (modules/invalidation.py
        ANNOUNCERS heal-act): twelve announcements within the debounce, one recompute of each
        source they touch, none of the others."""
        before = dict(world.calls)
        burst = ([I.ANNOUNCERS["heal-act"]] + [I.ANNOUNCERS["run-progress"]] * 6
                 + [I.ANNOUNCERS["device-ops"]] * 3 + [I.ANNOUNCERS["in-progress"]]
                 + [I.ANNOUNCERS["heal-act"]])
        assert len(burst) == 12
        for keys in burst:
            I.announce(list(keys), by="heal-act")
            world.now += 0.1
        S.step()
        assert world.calls == before, "nothing computed inside the debounce"
        world.now = T0 + S.DEBOUNCE_S + 0.01
        S.step()
        moved = set().union(*(set(k) for k in burst))
        touched = {n for n in NAMES if set(A.SOURCE_KEYS[n]) & moved}
        assert touched and touched != set(NAMES), "the burst touches some sources, not all"
        assert {n: world.n(n) - before[n] for n in NAMES} == \
            {n: (1 if n in touched else 0) for n in NAMES}

    def test_c911_a_rotations_announcement_reads_the_deploys_again(self, world):
        """A rotation's persistence can clear an unsaved-deploy row: its announcement (the
        Device page's rotation, and the scheduled one's) computes Deploys again at once,
        never at the page's next read."""
        for announcer in ("rotation", "scheduled-rotation"):
            before = world.n("deploy_source")
            I.announce(list(I.ANNOUNCERS[announcer]), by=announcer)
            world.now += S.DEBOUNCE_S + 1
            S.step()
            assert world.n("deploy_source") == before + 1, announcer

    def test_a_running_cards_steps_alone_recompute_nothing(self, world):
        before = dict(world.calls)
        for _ in range(20):
            I.announce(list(I.ANNOUNCERS["run-progress"]), by="run-progress")
        world.now += S.DEBOUNCE_S + 1
        S.step()
        assert world.calls == before

    def test_a_mutating_routes_invalidation_recomputes_only_its_sources(self, world):
        """A route's declared invalidation (the response's keys, `_declare_invalidations`),
        through the real app: only the sources its keys move are computed again."""
        import app as APP
        endpoint = next(e for e in sorted(I.mutating_endpoints(APP.app))
                        if {n for n in NAMES if set(A.SOURCE_KEYS[n]) & set(I.keys_for(e))}
                        and len({n for n in NAMES
                                 if set(A.SOURCE_KEYS[n]) & set(I.keys_for(e))}) < 3)
        expected = {n for n in NAMES if set(A.SOURCE_KEYS[n]) & set(I.keys_for(endpoint))}
        before = dict(world.calls)
        with APP.app.test_request_context("/v2/", method="POST"):
            from flask import request
            request.url_rule = next(r for r in APP.app.url_map.iter_rules()
                                    if r.endpoint == endpoint)
            APP.app.process_response(APP.app.make_response(
                ("{}", 200, {"Content-Type": "application/json"})))
        world.now += S.DEBOUNCE_S
        S.step()
        assert {n for n in NAMES if world.n(n) > before[n]} == expected, endpoint

    def test_an_acknowledgement_reassembles_at_once_and_computes_no_source(self, world):
        """The person's own press: re-assembled before its response is sent (its page redraws
        on the response), no source read, no debounce."""
        before, first = dict(world.calls), S.read()["store"]["checked_at"]
        world.now += 1
        S.mark(["acknowledgements"], by="attention.acknowledge")
        assert world.calls == before
        assert S.read()["store"]["checked_at"] == A._iso(world.now), "assembled at once"
        assert first != A._iso(world.now)

    def test_an_acknowledgement_while_a_computation_runs_never_waits(self, world):
        """A computation holding the store: the press returns at once, and its mark assembles
        after it (the debounce)."""
        import threading
        first = S.read()["store"]["checked_at"]
        held, done = threading.Event(), threading.Event()

        def hold():
            with S._compute:
                held.set()
                done.wait(5)
        t = threading.Thread(target=hold)
        t.start()
        assert held.wait(5)
        world.now += 1
        S.mark(["acknowledgements"], by="attention.acknowledge")
        assert S.read()["store"]["checked_at"] == first, "not assembled while it is held"
        done.set()
        t.join(5)
        world.now += S.DEBOUNCE_S
        S.step()
        assert S.read()["store"]["checked_at"] != first


class TestAFixThroughMercury:
    def test_its_row_clears_after_one_debounce_through_the_real_announce_path(self, world):
        world.rows["approvals_source"] = [_row("q1")]
        world.now += S.SLOW_S
        S.step()
        assert "approvals:q1" in _ids(S.read())
        pushed_at = len(world.pushed)
        world.rows["approvals_source"] = []         # the approval decided, in Mercury
        I.announce(["approvals"], by="approval queue")
        world.now += S.DEBOUNCE_S - 0.5
        S.step()
        assert "approvals:q1" in _ids(S.read()), "still inside the debounce"
        world.now += 0.5
        S.step()
        assert "approvals:q1" not in _ids(S.read())
        (room, msg), = world.pushed[pushed_at:]
        assert room == "attention:Lab" and msg["badge"]["n"] == 0, "the count pushed"
        # C2329: with the late source's name, which the pushed count's hover draws.
        assert msg["badge"].get("stale_source") == S.read()["badge"]["stale_source"], msg
        assert any(m["keys"] == ["attention"] for m in world.announced), "the list told"

    def test_through_a_mutating_routes_declared_invalidation(self, world):
        import app as APP
        world.rows["approvals_source"] = [_row("q2")]
        world.now += S.SLOW_S
        S.step()
        endpoint = next(e for e in sorted(I.mutating_endpoints(APP.app))
                        if "approvals" in I.keys_for(e))
        world.rows["approvals_source"] = []
        with APP.app.test_request_context("/v2/", method="POST"):
            from flask import request
            request.url_rule = next(r for r in APP.app.url_map.iter_rules()
                                    if r.endpoint == endpoint)
            APP.app.process_response(APP.app.make_response(
                ("{}", 200, {"Content-Type": "application/json"})))
        world.now += S.DEBOUNCE_S
        S.step()
        assert "approvals:q2" not in _ids(S.read()), endpoint


class TestTheCadence:
    def test_a_viewed_network_is_read_fast_and_an_idle_one_slowly(self, world):
        before = world.n("records_source")
        world.now += S.FAST_S
        S.step()
        assert world.n("records_source") == before, "idle: not yet"
        S.read()                                     # a page views it
        world.now += S.FAST_S
        S.step()
        assert world.n("records_source") == before + 1

    def test_an_alerting_source_is_read_fast_unviewed(self, world):
        world.rows["records_source"] = [_row("q3")]
        world.now += S.SLOW_S
        S.step()                                     # it now has a row
        before = world.n("records_source")
        world.now += S.FAST_S
        S.step()
        assert world.n("records_source") == before + 1
        assert world.n("job_health_source") == 1 + 1, "the quiet one at SLOW_S only"

    def test_the_template_check_runs_only_when_the_head_moves(self, world):
        assert world.n("template_behind_source") == 1
        world.now += S.SLOW_S * 3
        S.step()
        assert world.n("template_behind_source") == 1, "no commit: not read again"
        world.head = "h2"                           # a commit lands
        world.now += S.SLOW_S
        S.step()
        assert world.n("template_behind_source") == 2

    def test_a_row_that_clears_by_time_has_its_source_read_at_that_moment(self, world):
        """Sooner than its cadence (an alerting source's FAST_S): at the moment itself."""
        at = T0 + S.SLOW_S + S.FAST_S / 2
        world.rows["approvals_source"] = [_row("q4", clears_at=at)]
        world.now += S.SLOW_S
        S.step()
        before = world.n("approvals_source")
        world.now = at - 1
        S.step()
        assert world.n("approvals_source") == before, "not yet"
        world.rows["approvals_source"] = []
        world.now = at
        S.step()
        assert world.n("approvals_source") == before + 1
        assert "approvals:q4" not in _ids(S.read())

    def test_the_worker_sleeps_until_the_soonest_due_thing(self, world):
        S.mark(["drift"])
        assert S._seconds_to_next(world.now) == pytest.approx(S.DEBOUNCE_S)


class TestNeverWrongLookingRight:
    def test_a_failed_refresh_keeps_the_last_good_value_and_says_it_failed(self, world):
        world.rows["approvals_source"] = [_row("q5")]
        world.now += S.SLOW_S
        S.step()
        world.raises["approvals_source"] = "the queue's store is locked"
        world.now += S.FAST_S                        # alerting: read again fast
        S.step()
        page = S.read()
        assert "approvals:q5" in _ids(page), "the last good value is kept"
        (line,) = [s for s in page["sources"] if s["source"] == "approvals"]
        assert "the queue's store is locked" in line["failed"]["error"]
        assert line["failed"]["at"] == A._iso(world.now)
        assert page["store"]["failed"] == ["Approvals"]
        world.raises.clear()
        world.rows["approvals_source"] = []
        world.now += S.FAST_S
        S.step()
        page = S.read()
        assert page["store"]["failed"] == [] and "approvals:q5" not in _ids(page)

    def test_every_value_says_its_age(self, world):
        """C3402: the template check is computed again only when its head moves, so a head
        read unmoved checks it: its line says it was checked then, its value keeps the time
        it was computed, and it is never "the oldest" for a head that did not move."""
        world.now += S.SLOW_S
        S.step()                     # every source but the template check; the head read
        page = S.read()
        assert page["store"]["checked_at"] == A._iso(world.now)
        assert page["store"]["oldest_at"] == A._iso(world.now), \
            "every source checked now, the template check by its unmoved head"
        (tpl,) = [s for s in page["sources"] if s["source"] == "templates"]
        assert (tpl["read_at"], tpl["value_at"]) == (A._iso(world.now), A._iso(T0)), tpl
        assert world.n("template_behind_source") == 1, "checked, not computed again"
        assert all(s["read_at"] for s in page["sources"])

    def test_a_head_that_cannot_be_read_checks_nothing(self, world):
        """C3402: an unread head ("") is no check: the read that failed counts as a move and
        computes the template check again, and later unread heads leave it as old as that
        computation, the oldest."""
        world.head = ""
        world.now += S.SLOW_S
        S.step()                                     # moved from h1 to unread: computed
        computed = world.now
        assert world.n("template_behind_source") == 2
        world.now += S.SLOW_S
        S.step()                                     # unread again: no move, and no check
        page = S.read()
        assert world.n("template_behind_source") == 2
        assert page["store"]["oldest_at"] == A._iso(computed), page["store"]
        (tpl,) = [s for s in page["sources"] if s["source"] == "templates"]
        assert tpl["read_at"] == A._iso(computed), tpl

    def test_before_its_first_value_it_says_reading_and_fills_itself(self, world, monkeypatch):
        """With no page kept from before the start (3902b7ef keeps one; the next test draws
        it): nothing is claimed until the first value lands."""
        S.clear()
        _no_kept_page()
        calls = dict(world.calls)
        page = S.read()
        assert page["store"]["state"] == "reading" and page["rows"] == []
        assert S.badge() is None
        assert world.calls == calls, "a read computes nothing"
        S.step()
        assert world.pushed[-1][1]["badge"]["n"] == 0, "the count pushed when it lands"
        assert S.read()["store"]["state"] == "read"

    def test_a_page_kept_before_a_start_is_drawn_at_once_restored(self, world):
        """3902b7ef (the operator, 2026-11-16: "never a blank inbox after a deploy"): the page
        held before a start, kept on disk, is drawn at once after it, marked restored with its
        own age, while nothing is computed; the first value then replaces it."""
        world.rows["approvals_source"] = [_row("q8")]
        world.now += S.SLOW_S
        S.step()
        kept_at = S.read()["store"]["checked_at"]
        S.clear()                                    # a start: nothing held in memory
        calls = dict(world.calls)
        page = S.read()
        assert page["store"]["state"] == "read" and page["store"]["restored"] is True, page
        assert "approvals:q8" in _ids(page) and page["store"]["checked_at"] == kept_at
        assert world.calls == calls, "drawing the kept page computes nothing"
        world.rows["approvals_source"] = []
        S.step()
        assert "approvals:q8" not in _ids(S.read()) and not S.read()["store"].get("restored")

    def test_c4065_a_deleted_networks_kept_page_is_never_drawn_for_a_new_one(self, world):
        """C4065: deleting a network forgets its page, held and kept, so a new network of the
        same name draws "Reading" until its own first value, never the deleted one's rows."""
        world.rows["approvals_source"] = [_row("q8")]
        world.now += S.SLOW_S
        S.step()
        assert os.path.exists(S._kept_path("Lab"))  # noqa: SLF001 (floor: it was kept)
        S.forget("Lab")
        assert not os.path.exists(S._kept_path("Lab"))  # noqa: SLF001
        page = S.read("Lab")
        assert page["store"]["state"] == "reading" and "approvals:q8" not in _ids(page), page

    def test_c4065_a_network_deleted_by_another_process_loses_its_kept_page(self, world,
                                                                             monkeypatch):
        world.rows["approvals_source"] = [_row("q8")]
        world.now += S.SLOW_S
        S.step()
        assert os.path.exists(S._kept_path("Lab"))  # noqa: SLF001 (floor: it was kept)
        monkeypatch.setattr(S, "_exists", lambda name: name != "Lab")
        with S._lock:                                # noqa: SLF001 (the worker's own pass)
            S._known(world.now)                      # noqa: SLF001
        assert not os.path.exists(S._kept_path("Lab"))  # noqa: SLF001
        assert S.kept("Lab") is None

    def test_the_page_kept_for_the_next_start_is_masked_at_rest(self, world):
        """3902b7ef's kept page (FAST_LANE_DEBT.md, "Needs attention survives a restart": "the
        mask at rest" owed): a row's words holding a secret in config syntax are written to
        disk masked, as every drawing of the page is (`_keep`, `outbound.mask_payload`), and
        the page read back after a start carries the mask, never the value."""
        import json
        from modules import config
        planted = "snmp-server community Pl4ntedC0mmunity RO"
        world.rows["approvals_source"] = [A.row(
            source="approvals", kind="pending", key="q9", level="warning",
            what="An approval is waiting", cause=f"the line read: {planted}",
            action={"label": "Review the approval"})]
        world.now += S.SLOW_S
        S.step()
        path = os.path.join(config.DATA_DIR, S.HELD_DIR, "Lab.json")
        raw = open(path, encoding="utf-8").read()
        assert "Pl4ntedC0mmunity" not in raw and "snmp-server community" in raw, raw[:400]
        assert json.loads(raw)["rows"], "the row itself was kept"
        S.clear()                                    # a start
        page = S.read("Lab")
        assert page["store"].get("restored") is True
        row = next(r for r in page["rows"] if r["id"] == "approvals:q9")
        assert "Pl4ntedC0mmunity" not in json.dumps(row) and "community" in row["cause"], row

    def test_a_restored_page_is_not_known_to_the_incident_page_or_run_the_check_again(
            self, world):
        """The page kept before a start is drawn restored, never as a current read (the
        correctness review's G6 M3): until the first value of this start lands, the incident
        page says its item is not known ("reading"), never that it cleared, and Run the check
        again's answer waits for the held list, never "cleared", whatever the kept page
        lacks."""
        from modules import incident_page, recheck
        world.now += S.SLOW_S
        S.step()                                     # kept with no rows
        S.clear()                                    # a start
        page = S.read_masked("Lab")
        assert page["store"].get("restored") is True
        assert incident_page.item_of(page, "hi-x", [], "Lab", "s5")["state"] == "reading"
        got = recheck.checked_answer({"read_ok": True, "at": A._iso(world.now),
                                      "reader": "drift"}, "drift:s5")
        assert got.get("busy") is True and "cleared" not in (got.get("checked") or {}), got

    def test_a_network_that_held_a_value_never_draws_the_start_s_page_again(self, world,
                                                                             monkeypatch):
        """The kept page is drawn only before this start's first value of its network (the
        correctness review's G6 M3): a network forgotten after FORGET_S unviewed draws
        "Reading" on its next view, never the page read from disk at the start."""
        world.rows["approvals_source"] = [_row("q7")]
        world.now += S.SLOW_S
        S.step()
        S.clear()                                    # a start
        assert S.read("Lab")["store"].get("restored") is True
        world.rows["approvals_source"] = []
        S.step()                                     # this start's first value lands
        assert not S.read("Lab")["store"].get("restored")
        monkeypatch.setattr(S, "_current", lambda: "Other")   # Lab no longer the own network
        world.now += S.FORGET_S + 1
        S._known(world.now)                          # noqa: SLF001 (the store's own forgetting)
        page = S.read("Lab")
        assert page["store"]["state"] == "reading", page["store"]
        assert "approvals:q7" not in _ids(page)

    def test_a_change_inside_the_keep_window_is_kept_before_the_next_start(self, world):
        """The page kept for the next start is the newest held, at most KEEP_S late (the
        correctness review's G6 M4; 8814c5b5's stated bound): an assembly skipped inside the
        window is written by the worker's next pass once KEEP_S has passed, with nothing
        computed for it. Planted: a row that clears inside the window, its source then read
        only at the idle cadence (a raised row's source alerts, and is read again within
        FAST_S anyway), so a restart would restore a row that had cleared."""
        import json
        world.rows["approvals_source"] = [_row("q9")]
        world.now += S.SLOW_S
        S.step()                                     # written: the row
        world.rows["approvals_source"] = []
        world.now += 10
        S.refresh("Lab")                             # cleared inside the window: not written
        with open(S._kept_path("Lab"), encoding="utf-8") as fh:  # noqa: SLF001
            assert "approvals:q9" in [r["id"] for r in json.load(fh)["rows"]]
        world.now += S.KEEP_S
        calls = dict(world.calls)
        S.step()
        assert world.calls == calls, "the keep computes nothing"
        with open(S._kept_path("Lab"), encoding="utf-8") as fh:  # noqa: SLF001
            assert "approvals:q9" not in [r["id"] for r in json.load(fh)["rows"]]
        assert S._seconds_to_next(world.now) > 0                # noqa: SLF001 (nothing left due)


def _no_kept_page():
    """No page kept on disk from before this start."""
    try:
        os.remove(S._kept_path("Lab"))              # noqa: SLF001 (the store's own file)
    except FileNotFoundError:
        pass


class TestAClearDuringARead:
    def test_the_dropped_pass_pushes_nothing_and_the_next_pass_pushes_its_count(
            self, world, monkeypatch):
        """C4556: the store cleared while a pass read a source (the badge's browser test
        clears it at its start). That pass's count was pushed to nobody and recorded as the
        new holder's, so the next pass's equal count was never pushed: a page that connected
        in between drew its kept 0 for 9 s in a gate."""
        import threading

        gate, inside, calls = threading.Event(), threading.Event(), []

        def approvals_source():
            calls.append(world.now)
            if len(calls) == 1:
                inside.set()
                gate.wait(5)
            return A.source_result("approvals", "Approvals", read_at=world.now, took_ms=0,
                                   rows=[_row("q1")], checked="a test's queue")

        monkeypatch.setattr(A, "SOURCES", (approvals_source,))
        S.clear()
        t = threading.Thread(target=S.step)
        t.start()
        assert inside.wait(5), "floor: the pass is inside its read"
        S.clear()                                   # the clear, inside the read
        before = len(world.pushed)
        gate.set()
        t.join(5)
        assert [m["badge"]["n"] for _, m in world.pushed[before:]] == [], \
            "the dropped pass's count is pushed to nobody"
        assert S._nets.get("Lab") is None or S._nets["Lab"].value is None
        world.now += 0.2
        S.step()
        assert len(calls) == 2, "the next pass reads the source again"
        assert [m["badge"]["n"] for _, m in world.pushed[before:]] == [1], \
            "and pushes its count"


class TestNoRequestComputes:
    def test_the_three_routes_draw_what_is_held_and_compute_nothing(self, world):
        import app as APP
        client = APP.app.test_client()
        S.clear()
        _no_kept_page()
        before = dict(world.calls)
        for url in ("/v2/", "/v2/attention", "/v2/attention-count"):
            body = client.get(url).get_data(as_text=True)
            assert "Reading Needs attention" in body, url
        assert world.calls == before, "the first requests after a start computed nothing"
        S.step()
        world.rows["approvals_source"] = [_row("q6")]
        world.now += S.SLOW_S
        S.step()
        before = dict(world.calls)
        page = client.get("/v2/attention").get_data(as_text=True)
        count = client.get("/v2/attention-count").get_data(as_text=True)
        assert "An approval is waiting" in page and ">1</span>" in count.replace("\n", "")
        assert world.calls == before


class TestTheLiveConnection:
    def test_a_page_joins_its_network_and_is_sent_the_held_count(self, world, monkeypatch):
        import app as APP
        monkeypatch.setattr(S, "_room_emit",
                            lambda event, msg, room: APP.socketio.emit(event, msg, to=room))
        client = APP.socketio.test_client(APP.app, query_string="network=Lab")
        try:
            got = [m for m in client.get_received() if m["name"] == S.PUSH_EVENT]
            assert [m["args"][0]["badge"]["n"] for m in got] == [0], "sent on connect"
            assert "Lab" in S._watchers.values(), "a view of its network while connected"
            world.rows["approvals_source"] = [_row("q7")]
            world.now += S.FAST_S                    # viewed: fast
            S.step()
            got = [m for m in client.get_received() if m["name"] == S.PUSH_EVENT]
            assert [m["args"][0]["badge"]["n"] for m in got] == [1], "pushed to its room"
        finally:
            client.disconnect()
        assert "Lab" not in S._watchers.values()

    def test_a_count_that_did_not_move_is_not_pushed_again(self, world):
        sent = len(world.pushed)
        world.now += S.SLOW_S
        S.step()
        assert len(world.pushed) == sent


def _unusable(since):
    return A.row(source="baseline", kind="unusable", key="Lab:unusable", level="warning",
                 what="No stored fleet snapshot can be re-applied", cause="a test's snapshots",
                 action={"label": "Take a current fleet snapshot"}, since=since)


class TestASinceKeptAcrossReads:
    """C2028: a row whose ``since`` was its source's latest read (a fleet snapshot judged
    unusable at each read, a NetBox refresh or a drift run failing at each try, the records
    database failing at each check) looked minutes old while it stood. It now keeps when its
    condition began: the first sighting in Needs attention's record, or the reader's own
    first failing read."""

    def test_a_standing_condition_keeps_its_first_since_over_three_reads(self, world,
                                                                         monkeypatch, tmp_path):
        from modules import attention_record
        monkeypatch.setattr(attention_record, "path", lambda: str(tmp_path / "record.json"))
        seen = []
        for _ in range(3):
            world.now += S.SLOW_S
            world.rows["baseline_source"] = [_unusable(world.now)]   # each read's own time
            S.step()
            (r,) = [r for r in S.read()["rows"] if r["id"] == "baseline:Lab:unusable"]
            seen.append(r["since"])
            attention_record.observe(S.read(), now=world.now)   # the worker's sighting
        first = A._iso(T0 + S.SLOW_S)
        assert seen == [first, first, first], seen

    def test_only_a_declared_kind_moves_and_only_to_an_earlier_time(self):
        early, late = "2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z"
        later = A._iso(A._ts("2026-12-03T00:00:00Z"))
        moved = _unusable(A._ts(late))
        kept = A.row(source="drift", kind="failed", key="Lab:failed", level="unknown",
                     what="The last drift check for Lab failed", cause="a test's run",
                     action={"label": "Check now"}, since=A._ts(early))
        other = _row("q9", since=A._ts(late))
        attached = dict(_unusable(A._ts(late)), id="baseline:Other:unusable")
        other["attached"] = [attached]
        page = {"rows": [moved, kept, other], "mercury": []}
        n = A.keep_first_since(page, {moved["id"]: early, kept["id"]: later, other["id"]: early,
                                      attached["id"]: early})
        assert (moved["since"], kept["since"], other["since"], attached["since"]) == \
            (early, early, late, early)
        assert n == 2

    def test_the_records_databases_row_is_since_its_readers_first_failing_read(self,
                                                                             monkeypatch):
        from modules import records_db
        monkeypatch.setattr(records_db, "stores", lambda: ["receipts"])
        first, last = "2026-12-10T01:00:00Z", "2026-12-10T03:00:00Z"
        cached = {"state": "ok", "doc": {
            "failing_since": first, "stale_after_seconds": 3600,
            "last_attempt": {"at": last, "ok": False, "error": "connection refused"},
            "last_good": {"value_at": "2026-12-10T00:30:00Z", "value": {}}}}
        (r,) = [r for r in A.records_source(cached)["rows"] if r["kind"] == "unreachable"]
        assert r["since"] == first
