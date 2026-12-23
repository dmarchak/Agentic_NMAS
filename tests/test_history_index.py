"""History's sources held in the background (C3166, the timeline index, modules/history_index.py):
a view the person asks of the network's History (a filter, another window, Load more, a day
jumped to) reads no store on the request, and is the page the timeline reads now.

- **The same page:** THE timeline given the held reads (`history_sources.timeline(held=...)`)
  draws the rows, the place, Load more and what it could not reach exactly as it does reading
  every store now: on fake stores of thousands of rows, one paged and one not, walked page by
  page and filtered, and on the planted lab's real sources. A deep page the held rows stop
  above is read from that one store, as any short read is.
- **No store read on the request:** with the network held, History's page, its card and Load
  more call no source, and draw the reads' age; a device's view, and the network before it is
  held, still read now (the control).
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

    @pytest.mark.parametrize("kw", [{"device": "r3"}, {"call": "ai-1"}, {"commit": "abc"}])
    def test_a_device_a_call_or_a_commit_is_refused_held_reads(self, kw):
        with pytest.raises(ValueError, match="network's own view"):
            HS.timeline(None, members=[], held={}, **kw)


# ---------------------------------------------------------------------------- the requests

def _held(repo, monkeypatch):
    """The test's network held, as the worker's first pass holds it."""
    monkeypatch.setattr("modules.nsot.listref.resolve", lambda name: _ref(repo))
    HI.refresh("Lab")
    assert HI.held(_ref(repo)) is not None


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
