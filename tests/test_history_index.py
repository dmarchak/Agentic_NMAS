"""History's sources held in the background (C3166, the timeline index, modules/history_index.py):
a view the person asks of the network's History (a filter, another window, Load more, a day
jumped to) reads no store on the request, and is the page the timeline reads now.

- **The same page:** THE timeline given the held reads (`history_sources.timeline(held=...)`)
  draws the rows, the place, Load more and what it could not reach exactly as it does reading
  every store now: on fake stores of thousands of rows, one paged and one not, walked page by
  page and filtered, and on the planted lab's real sources. A deep page the held rows stop
  above is read from that one store, as any short read is.
- **No store read on the request:** with the network held, History's page, its card and Load
  more call no source, and draw the reads' age; so do a device's History tab and its Load more
  with the device held, its own view (a device's rows are not the network's filtered). A read
  held for another view (another device, the network's, other members) is never taken; a
  device not yet held, History's device filter, and the network before it is held, still read
  now (the controls).
- **When it reads:** a write's keys re-read only the sources they touch, once, a debounce after
  the first; a reader's announcement marks nothing; every source at least every `SLOW_S`; the
  git sources when the refs move while History is viewed; every source when the network's
  devices move; a read that moved the rows tells open pages, one that did not tells none; a
  failed read keeps the last reads and says so.
"""

import re
import types

import pytest

from modules import history_sources as HS
from tests.test_golden_repo import lab  # noqa: F401 (the fixture)
from tests.test_history_paging import BASE, Store, _iso, _rows, stores  # noqa: F401
from tests.test_history_v2 import _ref, client, repo  # noqa: F401 (the fixtures)
from tests.test_history_v2 import _rows as _drawn_rows


class _Index:
    """modules/history_index.py, imported when a test first asks it for a name, so this file
    collects where the index does not exist and each test's own body fails there
    (scripts/nmas-red-green). A test patches it by its dotted name."""

    def __getattr__(self, name):
        from modules import history_index
        return getattr(history_index, name)


HI = _Index()

#: What a page draws of a timeline, all equal between the held and the read-now pages; *total*,
#: *people*, *counts* and *identity* are of the rows a load kept, which held reads hold more of.
DRAWN = ("events", "more", "next", "unreached", "errors", "unborn", "limit")


def same_page(held, live):
    """The held page draws what the page read now draws (tests/test_history_index_sources.py
    holds the same on the planted lab's real sources)."""
    assert {k: held[k] for k in DRAWN} == {k: live[k] for k in DRAWN}
    assert held["total"] >= live["total"]


_same_page = same_page


def _fakes(stores):
    """A paged store and an unpaged one of 6,000 rows each, with kinds and people to filter;
    the paged one's held rows reach further back (every 20 s) than the unpaged one's."""
    p = Store(_rows("p", 6000, step=20), kind="golden", devices=["r3"],
              who="alex (host login, not verified)", verified="host-shell")
    u = Store(_rows("u", 6000, step=11, start=BASE - 3), paged=False, kind="commit",
              who="sam@example.invalid")
    stores(golden=p, commits=u)
    return p, u


class _Narrowing(Store):
    """A store whose rows name every device they are about, and only the one asked when a
    device is asked (the real sources' `_mine`/`_ours` narrowing of a row's devices)."""

    def __call__(self, ctx):
        out = super().__call__(ctx)
        if ctx["device"]:
            for e in out["events"]:
                e["devices"] = [d for d in e["devices"] if d == ctx["device"]]
        return out


class TestTheSamePage:
    def test_every_page_walked_is_the_page_read_now(self, stores):
        p, u = _fakes(stores)
        held = HS.full_reads(None, [])
        assert held["commits"]["more"] and len(held["commits"]["events"]) == HS.MAX_READ
        before, pages = None, 0
        for _ in range(40):
            live = HS.timeline(None, members=[], before=before)
            got = HS.timeline(None, members=[], before=before, held=held)
            _same_page(got, live)
            pages += 1
            if not live["more"]:
                break
            before = HS.parse_cursor(live["next"])[0]
        assert pages == 40, "the walk went 2,000 rows deep"

    @pytest.mark.parametrize("kw", [
        {"kinds": ["golden"]}, {"kinds": ["commits"]}, {"since_days": "1"},
        {"person": "alex"}, {"limit": 7}, {"unverified": True}, {"limit": 800}])
    def test_each_filter_is_the_page_read_now(self, stores, kw):
        _fakes(stores)
        held = HS.full_reads(None, [])
        _same_page(HS.timeline(None, members=[], held=held, **kw),
                   HS.timeline(None, members=[], **kw))

    def test_a_page_the_held_rows_stop_above_reads_that_store_alone(self, stores):
        p, u = _fakes(stores)
        held = HS.full_reads(None, [])
        p.reads.clear()
        u.reads.clear()
        # Past the unpaged store's MAX_READ newest held rows: it is read now, deeper.
        deep = HS.parse_cursor(f"{_iso(BASE - 11 * (HS.MAX_READ + 100))}~")[0]
        got = HS.timeline(None, members=[], before=deep, held=held)
        assert p.reads == [] and u.reads and min(u.reads) > HS.DEFAULT_LIMIT, (p.reads, u.reads)
        _same_page(got, HS.timeline(None, members=[], before=deep))
        # The control: a page inside the held rows reads neither store.
        p.reads.clear()
        u.reads.clear()
        HS.timeline(None, members=[], before=HS.parse_cursor(f"{_iso(BASE - 600)}~")[0],
                    held=held)
        assert p.reads == [] and u.reads == []

    @pytest.mark.parametrize("kw", [{"call": "ai-1"}, {"commit": "abc"}])
    def test_a_call_or_a_commit_is_refused_held_reads(self, kw):
        with pytest.raises(ValueError, match="no call or commit"):
            HS.timeline(None, members=[], held={}, **kw)

    @pytest.mark.parametrize("kw", [{}, {"kinds": ["golden"]}, {"limit": 7}, {"person": "alex"}])
    def test_a_device_s_tab_walked_held_is_the_tab_read_now(self, stores, kw):
        """A device's own view, read as its tab reads it (no members): its rows are the
        paged store's (about r3), none of the other's, and a third store's rows narrowed to
        the device asked, as four real sources narrow theirs (acknowledgements, Show
        commands, heartbeat windows, alert rule changes; measured on the host 2026-12-23), so
        the network's rows filtered are not the device's."""
        p, u = _fakes(stores)
        stores(golden=p, commits=u,
               narrowed=_Narrowing(_rows("n", 300, step=17), kind="golden",
                                   devices=["r3", "r4"]))
        held = HS.full_reads(None, None, device="r3")
        before, pages = None, 0
        for _ in range(12):
            live = HS.timeline(None, device="r3", before=before, **kw)
            _same_page(HS.timeline(None, device="r3", before=before, held=held, **kw), live)
            assert live["events"] and {e["devices"][0] for e in live["events"]} == {"r3"}
            pages += 1
            if not live["more"]:
                break
            before = HS.parse_cursor(live["next"])[0]
        assert pages >= 2, "more than one page walked"

    @pytest.mark.parametrize("made, asked", [
        ({"members": []}, {"device": "r3"}),                     # the network's, for a device
        ({"members": None, "device": "r3"}, {"members": []}),    # a device's, for the network
        ({"members": None, "device": "r4"}, {"device": "r3"}),   # another device's
        ({"members": ["r1"]}, {"members": ["r1", "r2"]}),        # other members
    ])
    def test_a_read_held_for_another_view_is_not_taken(self, stores, made, asked):
        p, u = _fakes(stores)
        held = HS.full_reads(None, made.pop("members"), **made)
        p.reads.clear()
        u.reads.clear()
        asked.setdefault("members", None)
        got = HS.timeline(None, held=held, **asked)
        assert p.reads and u.reads, "each store read now: no held read is this view's"
        _same_page(got, HS.timeline(None, **asked))
        # The control: the view's own held reads read neither store.
        own = HS.full_reads(None, asked["members"], device=asked.get("device", ""))
        p.reads.clear()
        u.reads.clear()
        HS.timeline(None, held=own, **asked)
        assert p.reads == [] and u.reads == []


# ---------------------------------------------------------------------------- the requests

def _held(repo, monkeypatch):
    """The test's network held, as the worker's first pass holds it."""
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
    HI.refresh("Lab")
    assert HI.held(_ref(repo)) is not None


def _held_device(repo, monkeypatch, device):
    """*device*'s tab held, as the worker's pass after its first ask holds it."""
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
    HI.refresh("Lab", device=device)
    assert HI.held(_ref(repo), device=device) is not None


def _counted(monkeypatch) -> list:
    """Every source read from now on, by name."""
    calls = []

    def counting(name, source):
        def read(ctx):
            calls.append(name)
            return source(ctx)
        return read
    monkeypatch.setattr(HS, "SOURCES", {n: counting(n, s) for n, s in HS.SOURCES.items()})
    return calls


class TestNoStoreReadOnTheRequest:
    @pytest.mark.parametrize("path", ["/v2/history?kind=goldens", "/v2/history?since=",
                                      "/v2/history/timeline?since=30"])
    def test_a_filtered_view_reads_no_store_and_draws_the_reads_age(self, client, repo,
                                                                     monkeypatch, path):  # noqa: F811
        _held(repo, monkeypatch)
        calls = _counted(monkeypatch)
        html = client.get(path).get_data(as_text=True)
        assert calls == [], calls
        assert _drawn_rows(html)[0], "rows drawn"
        assert re.search(r'hist-count" title="Read \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"', html)

    def test_load_more_reads_no_store(self, client, repo, monkeypatch):  # noqa: F811
        _held(repo, monkeypatch)
        first = HS.timeline(_ref(repo), since_days="", limit=1, members=["r2", "s4"])
        assert first["next"], "the lab holds more than one row"
        calls = _counted(monkeypatch)
        html = client.get("/v2/history/timeline/more", query_string={
            "since": "", "limit": "1", "before": first["next"]}).get_data(as_text=True)
        assert calls == [] and _drawn_rows(html)[0], calls

    def test_the_held_page_is_the_page_read_now(self, client, repo, monkeypatch):  # noqa: F811
        """By a second path: the same address with nothing held reads every store now."""
        _held(repo, monkeypatch)
        held = _drawn_rows(client.get("/v2/history?since=").get_data(as_text=True))
        HI.clear()
        calls = _counted(monkeypatch)
        live = _drawn_rows(client.get("/v2/history?since=").get_data(as_text=True))
        assert calls, "the control: nothing held, the stores are read"
        assert held == live and len(held[0]) >= 3

    def test_a_device_s_tab_and_its_load_more_read_no_store(self, client, repo,
                                                            monkeypatch):  # noqa: F811
        _held_device(repo, monkeypatch, "r2")
        first = HS.timeline(_ref(repo), device="r2", limit=1)
        assert first["next"], "r2 holds more than one row"
        calls = _counted(monkeypatch)
        html = client.get("/v2/device/r2/history").get_data(as_text=True)
        assert calls == [], calls
        assert _drawn_rows(html)[0], "rows drawn"
        assert re.search(r'hist-said" data-said title="Read \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"',
                         html), "the reads' age on the tab's newest line"
        more = client.get("/v2/device/r2/history/more",
                          query_string={"before": first["next"]}).get_data(as_text=True)
        assert calls == [] and _drawn_rows(more)[0], calls

    def test_the_device_s_held_tab_is_the_tab_read_now(self, client, repo,
                                                      monkeypatch):  # noqa: F811
        """By a second path: the same tab with nothing held reads every store now."""
        _held_device(repo, monkeypatch, "r2")
        held = _drawn_rows(client.get("/v2/device/r2/history").get_data(as_text=True))
        HI.clear()
        calls = _counted(monkeypatch)
        live = _drawn_rows(client.get("/v2/device/r2/history").get_data(as_text=True))
        assert calls, "the control: nothing held, the stores are read"
        assert held == live and len(held[0]) >= 2

    def test_another_device_s_tab_reads_now(self, client, repo, monkeypatch):  # noqa: F811
        """r2 held, s4 not: s4's tab reads its stores, and asks the index to hold it."""
        _held_device(repo, monkeypatch, "r2")
        calls = _counted(monkeypatch)
        client.get("/v2/device/s4/history")
        assert calls, "s4 is not held: read now"
        assert HI.held(_ref(repo), device="s4") is None, "asked: held from the next pass"
        HI.step()
        assert HI.held(_ref(repo), device="s4") is not None

    def test_a_device_s_view_still_reads_now(self, client, repo, monkeypatch):  # noqa: F811
        _held(repo, monkeypatch)
        calls = _counted(monkeypatch)
        client.get("/v2/history?device=r2&since=")
        assert calls, "a device's rows are not the fleet's filtered: read now"


# ---------------------------------------------------------------------------- when it reads

class _Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def net(stores, monkeypatch, tmp_path):
    """One registered network, "N", over three fake stores, the third under a git source's
    name (`golden`, one of `ON_REFS`); the index's clock and announcements caught."""
    from tests.registered_networks import register
    register(monkeypatch, tmp_path, "N")
    clock = _Clock()
    try:
        import modules.history_index  # noqa: F401
    except ImportError:          # a tree without the index (red-green's parent): each body fails
        pass
    else:
        monkeypatch.setattr("modules.history_index._clock", clock)
    ref = types.SimpleNamespace(name="N", repo_dir=None)
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: ref)
    monkeypatch.setattr("modules.nsot.listref.names", lambda: ["N"])
    members = {"now": ["r1"]}
    monkeypatch.setattr("modules.readers.history_newest.members", lambda r: members["now"])
    a, b, c = (Store(_rows(x, 5)) for x in "abc")
    stores(a=a, b=b, golden=c)
    monkeypatch.setattr(HS, "ANNOUNCED", {"a": ("goldens",), "b": ("reads",)})
    told = []
    monkeypatch.setattr("modules.invalidation.announce",
                        lambda keys, by: told.append((list(keys), by)))
    return types.SimpleNamespace(clock=clock, ref=ref, members=members, a=a, b=b, c=c,
                                 told=told)


def _reads(net):
    out = {k: len(getattr(net, k).reads) for k in "abc"}
    for k in "abc":
        getattr(net, k).reads.clear()
    return out


class TestWhenItReads:
    def test_the_first_pass_reads_every_source(self, net):
        assert HI.held(net.ref) is None, "nothing held: the caller reads now"
        assert HI.step() == 1 and _reads(net) == {"a": 1, "b": 1, "c": 1}
        assert HI.held(net.ref)["at"] == HI._iso(net.clock.t)

    def test_a_write_re_reads_what_it_touches_once_after_the_debounce(self, net):
        HI.step()
        _reads(net)
        HI.mark(["goldens"], by="deploy-job")
        net.clock.t += 1
        HI.mark(["goldens", "reads"], by="route:x")
        assert HI.step() == 0, "within the debounce: nothing yet"
        net.clock.t += HI.DEBOUNCE_S
        assert HI.step() == 1 and _reads(net) == {"a": 1, "b": 1, "c": 0}
        assert HI.step() == 0 and _reads(net) == {"a": 0, "b": 0, "c": 0}, "once"

    def test_a_reader_s_announcement_marks_nothing(self, net):
        HI.step()
        _reads(net)
        HI.mark(["goldens"], by="reader:history-newest")
        net.clock.t += HI.DEBOUNCE_S * 2
        assert HI.step() == 0 and _reads(net) == {"a": 0, "b": 0, "c": 0}

    def test_every_source_is_read_again_within_slow_s(self, net):
        HI.step()
        _reads(net)
        net.clock.t += HI.SLOW_S - 1
        assert HI.step() == 0
        net.clock.t += 1
        assert HI.step() == 1 and _reads(net) == {"a": 1, "b": 1, "c": 1}

    def test_the_refs_moving_while_viewed_re_reads_the_git_sources(self, net, monkeypatch):
        refs = {"now": "one"}
        monkeypatch.setattr(HS, "_refs", lambda d: refs["now"])
        assert "golden" in HI.ON_REFS and not {"a", "b"} & set(HI.ON_REFS)
        net.ref.repo_dir = "/nowhere"
        HI.step()
        _reads(net)
        refs["now"] = "two"
        net.clock.t += HI.HEAD_S
        assert HI.step() == 0, "not viewed: the refs are not compared"
        HI.held(net.ref)
        assert HI.step() == 1 and _reads(net) == {"a": 0, "b": 0, "c": 1}
        net.clock.t += HI.HEAD_S
        assert HI.step() == 0, "the refs did not move again"

    def test_the_network_s_devices_moving_re_reads_every_source(self, net):
        HI.step()
        _reads(net)
        net.members["now"] = ["r1", "r2"]
        HI.mark(["goldens"], by="route:x")
        net.clock.t += HI.DEBOUNCE_S
        HI.step()
        assert _reads(net) == {"a": 1, "b": 1, "c": 1}
        assert HI.held(net.ref)["members"] == ["r1", "r2"]

    def test_a_read_that_moved_the_rows_tells_open_pages_and_one_that_did_not_tells_none(
            self, net):
        HI.step()
        assert net.told == [(["history_index"], "reader:history-index")]
        net.told.clear()
        HI.mark(["goldens"], by="route:x")
        net.clock.t += HI.DEBOUNCE_S
        HI.step()
        assert net.told == [], "the same rows"
        net.a.rows = _rows("new", 1, start=BASE + 60) + net.a.rows
        HI.mark(["goldens"], by="route:x")
        net.clock.t += HI.DEBOUNCE_S
        HI.step()
        assert net.told == [(["history_index"], "reader:history-index")]

    @pytest.mark.parametrize("change", ["who", "verified"])
    def test_a_row_changed_in_place_tells_open_pages(self, net, change):
        """C4651: a mark, a verdict, an outcome or a person changes a row without changing its
        time (and most rows carry no id): a Right pressed on History's dry-run record is
        drawn by the page's next read of the held rows, so the index tells open pages when
        any part of a row moved, and the held read carries it."""
        HI.step()
        net.told.clear()
        setattr(net.a, change, "op@example.com" if change == "who" else "access")
        HI.mark(["goldens"], by="route:x")
        net.clock.t += HI.DEBOUNCE_S
        HI.step()
        assert net.told == [(["history_index"], "reader:history-index")]
        held = HI.held(net.ref)["reads"]["a"]["events"]
        assert all(e.get(change) == ("op@example.com" if change == "who" else "access")
                   for e in held)

    def test_a_failed_read_keeps_the_last_reads_and_says_so(self, net, monkeypatch):
        HI.step()
        before = HI.held(net.ref)

        def broken(ref, members, names=None):
            raise OSError("the receipts moved")
        monkeypatch.setattr(HS, "full_reads", broken)
        net.clock.t += HI.SLOW_S
        HI.step()
        got = HI.held(net.ref)
        assert got["reads"] == before["reads"] and got["at"] == before["at"]
        assert got["why"] == "the history index's newest read failed: OSError: the receipts moved"

    def test_a_device_asked_for_is_held_apart_until_keep_s_passes_unasked(self, net):
        HI.step()
        _reads(net)
        assert HI.held(net.ref, device="r1") is None, "its first ask: read now"
        assert HI.step() == 1 and _reads(net) == {"a": 1, "b": 1, "c": 1}, "the device alone"
        got = HI.held(net.ref, device="r1")
        assert {r["held_for"] for r in got["reads"].values()} == {("r1", None)}
        assert {r["held_for"] for r in HI.held(net.ref)["reads"].values()} == {("", ("r1",))}
        held_views = lambda: sorted(k[1] for k in HI._nets)   # noqa: E731 (asking would ask)
        net.clock.t += HI.KEEP_S - 1
        assert HI.step() == 2 and _reads(net) == {"a": 2, "b": 2, "c": 2}, "both views' slow"
        assert held_views() == ["", "r1"], "asked within KEEP_S: kept"
        net.clock.t += 1
        assert HI.step() == 0 and held_views() == [""], "unasked for KEEP_S: dropped, unread"
        assert HI.held(net.ref, device="r1") is None, "asked again: read now, held next pass"

    def test_a_write_re_reads_what_it_touches_on_each_view_held(self, net):
        HI.held(net.ref, device="r1")
        assert HI.step() == 2
        _reads(net)
        HI.mark(["goldens"], by="route:x")
        net.clock.t += HI.DEBOUNCE_S
        assert HI.step() == 2 and _reads(net) == {"a": 2, "b": 0, "c": 0}

    def test_a_write_s_announcement_reaches_the_index(self, net):
        """Through the announcement path's own hook (`invalidation._changed`): the source its
        key touches is read again after the debounce, and no other."""
        from modules import invalidation
        HI.step()
        _reads(net)
        invalidation._changed(["goldens"], "deploy-job")
        net.clock.t += HI.DEBOUNCE_S
        assert HI.step() == 1 and _reads(net) == {"a": 1, "b": 0, "c": 0}


def test_the_worker_starts_once():
    started = []
    HI._started[0] = False
    try:
        assert HI.start(spawn=started.append) is True
        assert HI.start(spawn=started.append) is False
        assert started == [HI.run]
    finally:
        HI._started[0] = False
