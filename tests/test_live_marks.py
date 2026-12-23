"""A person's Right / Wrong mark survives a live refresh on every page that draws one (C2810's
harness, the operator's requirement: "its harness checks must cover scroll, focus, open
disclosures, input text and Right/Wrong marks on every live page"; the charter's "Human-facing
means human-readable", rule 6), and C2841's one measurement.

The mark control (`templates/v2/_heal_mark.html`, board H artboard C) is drawn under a dry-run
record's History row (`history_sources.heal`, `_timeline.html`): on History and on the device
page's History tab. Needs attention's dry-run row draws none (its action names the record on
History). On test_device_v2's lab (network Lab, r3), with Lab marked lab and in dry run, the
record is a REAL decision: a configuration change from outside Mercury sighted into r3's
incident, settled on its departure and decided by the real decision (`decide.run`, its sources
tests/test_heal_decide.py's `Fake`), so it stands on its would-heal (C2813).

- **The mark kept:** each page, in a real browser, its record opened and scrolled to the
  middle; Right pressed; the page's live keys fired; the mark is recorded (the POST reached the
  app, `decisions.find`) and still drawn as marked, the region never replaced.
- **C2841 (two of the operator's four Right marks never posted):** the record opened and the
  pointer on Right; a later decision on r3 lands and a live refresh merges it in; then the press
  at the place the person aimed. Measured both ways the later decision comes:
  - a later incident of r3 held (W2's and W4's shape before C2813: r8's drift trigger opened a
    second incident): its row arrives above the open record, in the window, and pushes it down;
  - the same incident decided again, held (C2813's standing incident sent back by another
    change): the record's row was a new row (its id the hash of its newest time and words), and
    its Right no longer drawn; since C2850 the row is its incident's (`"h-" + incident`), the
    same row, and while the person points into it it keeps its place (`pinnedIn`), going to
    its place once the pointer leaves.
"""
import json
import time

import pytest

from tests.test_device_v2 import lab  # noqa: F401 - the fixture
from tests.test_heal_decide import GOLDEN, ROUTE4, Fake, iso
from tests.test_swaps_in_a_browser import READY, SETTLED, served  # noqa: F401

#: C1522: these pages' readers write their stores; each test keeps them in its own folder.
pytestmark = pytest.mark.usefixtures("reader_stores_in_tmp")

NET, HOST = "Lab", "r3"


def _incident():
    from modules.heal import incidents as I
    return next(i for i in I.read(NET)["incidents"]
                if i["state"] in I.OPEN_STATES and i["device"] == HOST)


def _change(at, n):
    """A configuration change from outside Mercury on r3 at *at* (the logs-tail step's trigger)."""
    from modules.heal import incidents as I
    I.sight(NET, HOST, {"kind": "config_change", "key": f"cfg:{n}", "epoch": at, "at": iso(at),
                        "source": "logs-tail", "attribution": {"by": "outside"},
                        "person": {"user": "alice", "words": "the account alice on vty0"},
                        "words": "CONFIG_I"}, now=at)


def _decide(running, at, **fake):
    """Settle r3's watching incident on *running*'s departure and run the real decision."""
    from modules.drift_check import departure, drift_diff
    from modules.heal import decide as DC
    from modules.heal import incidents as I
    I.settle(NET, _incident()["id"], {"state": "persisted", "words": "two reads",
                                      "operands": {"departure": departure(
                                          drift_diff(GOLDEN, running, HOST))}}, at - 5)
    (d,) = DC.run(NET, now=at, sources=Fake(running, **fake))["decided"]
    return d


@pytest.fixture
def marks(lab, tmp_path, monkeypatch):  # noqa: F811
    """Lab marked lab and in dry run, r3's would-heal decided; the mark POSTs counted. The
    network's heal store under this test's folder (`config.list_data_path`, which the lab
    leaves pointing at the shared store), and the installation's own stores too
    (`config.DATA_DIR`): History draws the rows every network shares that name r3 (the
    break-glass exports, reveals, rotations, settings), and the session's held what earlier
    tests wrote, so what these pages drew depended on which tests ran first.

    In place of those, the shape they had, planted: two identical records of r3 (a break-glass
    record exported twice in one second) between the dry-run record and the decision that
    follows it. Rows between the two put the record's next row above it, not after it; two
    identical rows drew one id twice (measured 2026-11-09, 96 files of the gate's browser3
    shard before this file: "7 new, show them" for one new row, and Right drawn twice, the
    first copy hidden)."""
    import app as A
    from modules import breakglass as bg
    from tests.test_heal_policy import confirm, mark
    monkeypatch.setattr("modules.config.LISTS_DIR", str(tmp_path / "lists"))
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setattr("modules.config.DATA_DIR", str(data))
    for target, value in (("modules.restarts.explained_by", lambda d, n, now, **kw: None),
                          ("modules.nsot.device_ops.holder", lambda n, d: None),
                          ("modules.change_windows.holding", lambda now=None, given=None: None),
                          ("modules.heal.detect.wake", lambda: None),
                          ("modules.nsot.removal.host_addresses", lambda: ["192.0.2.60"])):
        monkeypatch.setattr(target, value)
    mark(NET)
    confirm(NET, heal_mode="dry_run")
    now = time.time()
    _change(now - 600, 1)
    d = _decide(GOLDEN + ROUTE4, now - 400)
    assert d["outcome"] == "would_heal", d
    for _ in range(2):
        bg.record_export(str(data), list_name=NET, path="/dev/shm/nmas-breakglass.bg",
                         key_fingerprint="ab12", actor="alex@example.com", at=now - 200,
                         devices=[{"hostname": HOST, "username": "nmas", "password": "x"}])
    posts = []
    view = A.app.view_functions["heal_proposal_v2.mark"]

    def counted(**kw):
        posts.append(kw.get("decision_id"))
        return view(**kw)
    monkeypatch.setitem(A.app.view_functions, "heal_proposal_v2.mark", counted)
    return {"decision": d["decision"], "posts": posts, "now": now}


def _card(decision):
    return f"document.getElementById('heal-mark-{decision}')"


def _open(b, decision):
    """The record's row opened and scrolled to the middle of the window."""
    b.js(f"var c = {_card(decision)}; c.closest('details.tl-row').open = true;"
         " c.scrollIntoView({block: 'center'}); return 1")
    b.wait_for(f"var c = {_card(decision)}; return !!c && c.offsetParent !== null", 10)


def _keys(b):
    """Every live key the page's regions hear."""
    return b.js("var k = {}; document.querySelectorAll('[hx-trigger*=\"nmas:\"]').forEach("
                "function (r) { (r.getAttribute('hx-trigger').match(/nmas:[a-z_]+/g) || [])"
                ".forEach(function (x) { k[x.slice(5)] = 1; }); }); return Object.keys(k)")


def _refresh(b):
    # C2406: History's timeline hears `history` debounced 2 s, so another region settles first;
    # the refresh is done once a region hearing `history` has settled too.
    b.js("window.__settled = 0; window.__historySettled = 0;"
         " document.addEventListener('htmx:afterSettle', function (e) { window.__settled++;"
         " var t = e.target; if (t && t.closest && t.closest('[hx-trigger*=\"nmas:history\"]'))"
         " window.__historySettled++; }); return 1")
    keys = _keys(b)
    for key in keys:
        b.js("htmx.trigger(document.body, 'nmas:' + arguments[0]); return 1", key)
    history = "window.__historySettled > 0 && " if "history" in keys else ""
    b.wait_for(f"return window.__settled > 0 && {history}{SETTLED}", 20)
    b.wait_for(f"return {SETTLED}", 20)


def _press_at(b, x, y):
    """A real press (WebDriver's pointer actions) at viewport *x*, *y*, where the person aimed."""
    b._call("POST", f"/session/{b.session}/actions", {"actions": [{
        "type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"},
        "actions": [{"type": "pointerMove", "duration": 0, "x": int(x), "y": int(y),
                     "origin": "viewport"},
                    {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0}]}]})
    b._call("DELETE", f"/session/{b.session}/actions")


RIGHT = "button[hx-vals*=yes]"
PAGES = ["/v2/history", "/v2/device/r3?tab=history"]


@pytest.mark.parametrize("url", PAGES)
def test_a_right_mark_is_recorded_and_kept_through_a_live_refresh(served, marks, url):  # noqa: F811
    from modules.heal import decisions
    srv, b = served
    did = marks["decision"]
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    _open(b, did)
    region = b.js(f"var r = {_card(did)}.closest('[hx-trigger*=\"nmas:\"]');"
                  " window.__region = r; return r ? (r.id || r.tagName) : ''")
    assert region, f"{url}: the record is drawn in no live region"
    b.click(f"#heal-mark-{did} {RIGHT}")
    b.wait_for(f"return /Marked right by you/.test({_card(did)}.textContent) && {SETTLED}", 15)
    assert marks["posts"] == [did], f"{url}: the press sent {marks['posts']}"
    assert (decisions.find(NET, did).get("mark") or {}).get("right") is True
    _refresh(b)
    got = b.js(f"var c = {_card(did)}; return {{marked: !!c && /Marked right by/.test("
               "c.textContent), open: !!c && c.closest('details.tl-row').open,"
               " same: document.contains(window.__region),"
               f" drawn: document.querySelectorAll('[id=\"heal-mark-{did}\"]').length}}")
    assert got == {"marked": True, "open": True, "same": True, "drawn": 1}, f"{url}: {got}"
    # And a fresh load draws it as marked, by the person, never as unmarked.
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    assert b.js(f"return /Marked right by /.test({_card(did)}.textContent)"), url


@pytest.fixture
def held_index(marks):
    """C4652: the timeline index's worker running in the served app, as on the host, so both
    pages draw History's held reads (`history_index.held`; the network's page falls back to
    them while the newest-rows reader holds nothing, as here) and a write reaches them through
    the index's own mark, debounce, re-read and announcement. A test session starts no worker
    and clears the index, so every other History test draws what it reads now."""
    import threading
    from modules import history_index as HI
    from modules.nsot import listref
    HI.clear()
    stop = threading.Event()
    worker = threading.Thread(target=HI.run, args=(stop,), name="test-history-index",
                              daemon=True)
    worker.start()
    ref = listref.resolve(NET)
    # The lab's first pass reads in well under a second here; 20 s is a bound, not a pace.
    deadline = time.monotonic() + 20
    while HI.held(ref) is None or HI.held(ref, device=HOST) is None:
        assert time.monotonic() < deadline, "the timeline index held nothing for 20 s"
        time.sleep(0.1)
    yield HI
    stop.set()
    HI._wake.set()
    worker.join(10)
    HI.clear()


#: Each redraw of a region hearing History's keys, by the event that asked for it, and each
#: change of the page while the record is drawn unmarked after it was drawn marked.
_WATCH = (
    "window.__heard = []; window.__unmarked = 0; window.__wasMarked = false;"
    " document.addEventListener('htmx:afterSettle', function (e) {"
    "   var c = e.detail && e.detail.requestConfig, t = c && c.triggeringEvent;"
    "   if (t && /^nmas:history/.test(t.type)) window.__heard.push(t.type); });"
    " new MutationObserver(function () {"
    "   var c = document.getElementById('heal-mark-' + arguments_did);"
    "   var marked = !!c && /Marked right by/.test(c.textContent);"
    "   if (marked) window.__wasMarked = true;"
    "   else if (window.__wasMarked) window.__unmarked++;"
    " }).observe(document.body, {childList: true, subtree: true, characterData: true});"
    " return 1")


#: The index's re-read of the heal source after a mark, as measured on the host on
#: 2026-12-23 (median 467 ms, at most 903 ms over 5 runs of the network's view): here it
#: takes a few ms, so the race C4654 names is run at the host's pace too.
HOST_REREAD_S = 0.6


@pytest.mark.parametrize("reread_s", [0.0, HOST_REREAD_S], ids=["here", "at-the-host-s-pace"])
@pytest.mark.parametrize("url", PAGES)
def test_c4652_a_mark_on_the_held_reads_is_never_drawn_unmarked_again(served, marks,  # noqa: F811
                                                                     held_index, url,
                                                                     reread_s, monkeypatch):
    """The same press on the path the host's pages take: the page drawn from the index's held
    reads; Right pressed; the index's announcement after its re-read lands, and the write's
    own `history` redraw is past, with no key fired by the test; the record is drawn marked at
    the end, and never drawn unmarked after its own answer drew it marked (C4651's stale mark,
    C4654's measurement)."""
    from modules import history_sources as HS
    if reread_s:
        full_reads = HS.full_reads

        def at_the_host_s_pace(ref, members, names=None, **kw):
            if names:                    # a re-read of the sources a write touched
                time.sleep(reread_s)
            return full_reads(ref, members, names, **kw)
        monkeypatch.setattr(HS, "full_reads", at_the_host_s_pace)
    got = _pressed_on_held(served, marks, url, "history_index")
    if reread_s:
        # The race ran: the write's own redraw drew the held rows from before the re-read
        # landed (measured: first in every run at this pace), and the person's answer stood.
        assert got["heard"][:2] == ["nmas:history", "nmas:history_index"], f"{url}: {got}"


def _pressed_on_held(served, marks, url, key):  # noqa: F811
    """Right pressed on *url* drawn from a held store whose own redraw is heard as *key*; the
    page's redraws after it watched with no key fired by the test. Returns what was heard and
    drawn once that store's redraw has landed and the write's own `history` one is past."""
    srv, b = served
    did = marks["decision"]
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    # The held reads' time, on hover: the count's on the network's page, the summary's on
    # the device's tab (`_history_timeline.html`, `_history.html`).
    assert b.js("return !!document.querySelector("
                "'.hist-count[title^=\"Read \"], .hist-said[title^=\"Read \"]')"), \
        f"{url}: the page was not drawn from the held reads"
    _open(b, did)
    b.js(_WATCH.replace("arguments_did", json.dumps(did)))
    b.js("window.__pressedAt = performance.now(); return 1")
    b.click(f"#heal-mark-{did} {RIGHT}")
    b.wait_for(f"return /Marked right by you/.test({_card(did)}.textContent) && {SETTLED}", 15)
    assert marks["posts"] == [did], f"{url}: the press sent {marks['posts']}"
    # The store's redraw once it has read again (its debounce, 2 s after the write, then its
    # read: about 2.2 s here), and past the write's own `history` redraw (2 s after its push),
    # which the store's swap may already have replaced (measured: 1 run in 13 heard the index
    # twice and `history` never, drawn marked): 3 s after the press, bound at 20.
    try:
        b.wait_for(f"return window.__heard.indexOf('nmas:{key}') >= 0"
                   " && performance.now() - window.__pressedAt > 3000 && " + SETTLED, 20)
    except AssertionError:
        said = b.js(f"var c = {_card(did)}; return {{heard: window.__heard, marked: !!c &&"
                    " /Marked right by/.test(c.textContent), unmarked: window.__unmarked}")
        raise AssertionError(f"{url}: the {key} redraw not heard within 20 s: {said}") \
            from None
    got = b.js(f"var c = {_card(did)}; return {{marked: !!c && /Marked right by/.test("
               "c.textContent), unmarked: window.__unmarked, heard: window.__heard}")
    assert got["marked"] and got["unmarked"] == 0, f"{url}: {got}"
    return got


@pytest.fixture
def held_newest(marks, monkeypatch):
    """C4655: the history-newest reader's rows held for Lab, and the reader woken in the served
    app by a write as on the host (`reader_wakes.wake` asks only a reader running in the
    process, and a test session runs none), so History as it opens draws its rows
    (`routes.v2._history_view`) and a write reaches the page through the reader's debounce,
    re-read and announcement."""
    from modules import reader_job
    from modules.nsot import listref
    from modules.readers import history_newest as HN
    reader = next(r for r in reader_job.readers() if r.name == HN.NAME)
    reader_job.run_once(reader)
    assert HN.held(listref.resolve(NET))["h"] is not None, "the reader held nothing for Lab"
    monkeypatch.setattr(reader_job, "running", lambda name: name == HN.NAME)
    return HN


#: The history-newest reader's run on the host, 2026-12-23 (took_ms 3,379): its re-read after
#: a write, against a few ms here.
HOST_NEWEST_S = 3.4


@pytest.mark.parametrize("read_s", [0.0, HOST_NEWEST_S], ids=["here", "at-the-host-s-pace"])
def test_c4655_a_mark_on_history_as_it_opens_is_drawn_from_the_newest_rows_held(  # noqa: F811
        served, marks, held_newest, read_s, monkeypatch):
    """History as it opens, on the path the host's page takes: drawn from the history-newest
    reader's held rows; Right pressed; the reader woken by the mark's write, its re-read and
    its announcement (`history_newest`) landing with no key fired by the test; the record
    drawn marked at the end, and never unmarked after its answer drew it so."""
    HN = held_newest
    if read_s:
        newest = HN.newest

        def at_the_host_s_pace(ref, devices):
            time.sleep(read_s)
            return newest(ref, devices)
        monkeypatch.setattr(HN, "newest", at_the_host_s_pace)
    got = _pressed_on_held(served, marks, "/v2/history", "history_newest")
    if read_s:
        assert got["heard"][:2] == ["nmas:history", "nmas:history_newest"], got


def _later_held(marks, same_incident):
    """A later decision on r3, held (guard 4: its golden departs from intent): in the same
    incident (C2813's standing incident sent back to watching by another change), or in a later
    incident (before C2813 the first closed at its decision, so the next change opened another).
    Since C3909 the decision makes a departing golden a can't-fix; held decisions of that guard
    stay in the records the pages draw, so its guard 4 is judged by `guards.g4_golden` (the hold
    as it was) in place of `decide._g4`."""
    from modules.heal import decide as DC
    from modules.heal import guards
    from modules.heal import incidents as I

    def g4_as_recorded_before(network, device, src, dev):
        golden = src.golden(device, dev)
        return guards.g4_golden(golden), golden
    now = time.time()
    if not same_incident:
        I.close(NET, _incident()["id"], "decided (an incident closed at its decision, before "
                                        "C2813)", now=now - 30)
    _change(now - 20, 2)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(DC, "_g4", g4_as_recorded_before)
        d = _decide(GOLDEN + ROUTE4, now - 10, state="departs")
    assert d["outcome"] == "held", d
    return d


def _move_to(b, x, y):
    """The person's pointer moved onto viewport *x*, *y* (aiming), nothing pressed."""
    b._call("POST", f"/session/{b.session}/actions", {"actions": [{
        "type": "pointer", "id": "mouse", "parameters": {"pointerType": "mouse"},
        "actions": [{"type": "pointerMove", "duration": 0, "x": int(x), "y": int(y),
                     "origin": "viewport"}]}]})


@pytest.mark.parametrize("same_incident", [False, True], ids=["a later incident held",
                                                              "the same incident held"])
@pytest.mark.parametrize("url", PAGES)
def test_c2841_right_pressed_as_a_later_decision_lands_is_recorded(served, marks, url,  # noqa: F811
                                                                   same_incident):
    """The conditions in C2841's row: the dry-run record opened and the pointer on Right; a
    later decision of r3 (held) is recorded and a live refresh merges it in; the press lands
    where the person aimed. It must reach the app and be drawn as marked. Before the fix the
    later incident's row was drawn above the record in the window, Right moved 38 px down and
    the press landed on the record's step log; with the same incident, Right was not drawn at
    all once the incident's newest outcome was held (measured 2026-11-09, both pages).

    With rows between the record and the later decision (`marks`' two identical break-glass
    records): the incident's next row was drawn above the record, hidden, holding the first
    `#heal-mark-…` of the page, so Right's answer went there; and the second identical record
    was drawn again as new on every refresh, "2 new" for one (measured 2026-11-09)."""
    from modules.heal import decisions
    srv, b = served
    did = marks["decision"]
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    _open(b, did)
    aim = b.js(f"var r = {_card(did)}.querySelector('{RIGHT}').getBoundingClientRect();"
               " return {x: r.left + r.width / 2, y: r.top + r.height / 2}")
    _move_to(b, aim["x"], aim["y"])
    _later_held(marks, same_incident)
    _refresh(b)
    moved = b.js(f"var c = {_card(did)}; var r = c ? c.querySelector('{RIGHT}') : null;"
                 " if (!r) return null; var box = r.getBoundingClientRect();"
                 " return Math.abs(box.top + box.height / 2 - arguments[0])", aim["y"])
    assert moved is not None and moved < 1, f"{url}: Right is gone or moved: {moved}"
    _press_at(b, aim["x"], aim["y"])
    b.wait_for(f"return /Marked right by you/.test(({_card(did)} || {{}}).textContent || '')"
               f" && {SETTLED}", 15)
    assert marks["posts"] == [did], f"{url}: the press sent {marks['posts']}"
    assert (decisions.find(NET, did).get("mark") or {}).get("right") is True
    # The later decision's row was held, not lost: counted, and drawn when asked.
    if not same_incident:
        said = b.js("return (document.querySelector('.live-new button') || {}).textContent || ''")
        assert said == "1 new, show them", f"{url}: {said!r}"
    # Drawn again from the server, the record still carries its mark.
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    assert b.js(f"return /Marked right by /.test({_card(did)}.textContent)"), url


def test_an_incident_decided_again_still_draws_its_dry_run_s_mark(marks):
    """C2841's second half, without a browser: History's row for an incident whose newest
    decision is held after its dry run still carries the dry run's Right / Wrong (Needs
    attention still asks for it)."""
    import types

    from modules import history_sources as HS
    _later_held(marks, same_incident=True)
    ctx = {"ref": types.SimpleNamespace(name=NET), "device": "", "limit": 50, "since": None,
           "until": None, "members": None, "inventory": {HOST}}
    (e,) = [x for x in HS.heal(ctx)["events"]]
    assert e["outcome"] == "held"
    assert e["heal_mark"] == {"list": NET, "decision": marks["decision"], "unreadable": "",
                              "mark": None}, e.get("heal_mark")


# C2850: History's self-healing row is its incident's. Keyed by the hash of its newest time and
# words, an incident decided again (C2813) was a new row: a live refresh removed the row a
# person had open and drew a closed one in its place, or, with the pointer on Right, kept the
# old row and drew the new one beside it (the record twice) until the press or the pointer's
# leaving removed the one the person had open. Keyed by its incident, it is the same row; the
# merge leaves it where it is while it holds the control under the pointer (at every level it
# sits under, `pinnedIn` in static/js/nmas_v2.js), and once the pointer leaves it goes to the
# place the server draws it (C4223's re-merge on leave).


def _heal_ctx():
    import types
    return {"ref": types.SimpleNamespace(name=NET), "device": "", "limit": 50, "since": None,
            "until": None, "members": None, "inventory": {HOST}}


def test_c2850_an_incident_s_row_keeps_its_id_when_decided_again(marks):
    """Without a browser: the self-healing row's id (its address, Load more's cursor and the
    key a live refresh merges it by) is its incident's, the same before and after the
    incident is decided again, while its time and words change."""
    from modules import history_sources as HS
    incident = _incident()["id"]
    (before,) = HS._read("heal", HS.heal, _heal_ctx())["events"]
    _later_held(marks, same_incident=True)
    (after,) = HS._read("heal", HS.heal, _heal_ctx())["events"]
    assert (before["at"], before["outcome"]) != (after["at"], after["outcome"]), (before, after)
    assert before["id"] == after["id"] == f"h-{incident}", (before["id"], after["id"])
    # Still an id Load more's cursor takes (`parse_cursor`).
    assert HS.parse_cursor(f"{after['at']}~{after['id']}")[0] is not None


#: The ids of the region `arguments[0]`'s top-level History rows as drawn, hidden ones left out.
ROWS = ("(function (id) { var out = [];"
        " document.getElementById(id).querySelectorAll('details.tl-row').forEach(function (d) {"
        " if (!d.parentNode.closest('details.tl-row') && !d.hidden) out.push(d.id); });"
        " return out; })(arguments[0])")


def _the_row(b, did):
    """What the page draws of the record: how many copies of its mark card (hidden ones
    included), whether its row is the one the person opened (`window.__row`), open, its line,
    and the "N new, show them" note."""
    return b.js(f"var c = {_card(did)}, d = c ? c.closest('details.tl-row') : null;"
                f" return {{drawn: document.querySelectorAll('[id=\"heal-mark-{did}\"]').length,"
                " same: d === window.__row, open: !!d && d.open, hidden: !!d && d.hidden,"
                " line: d ? d.querySelector('.hist-what').textContent : '',"
                " note: (document.querySelector('.live-new button') || {}).textContent || ''}")


def _start(b, srv, url, did):
    b.go(srv.url(url))
    b.wait_for(READY + f" && !!{_card(did)}", 20)
    _open(b, did)
    return b.js(f"var c = {_card(did)}; window.__row = c.closest('details.tl-row');"
                " return c.closest('[hx-trigger*=\"nmas:\"]').id")


@pytest.mark.parametrize("url", PAGES)
def test_c2850_an_open_row_stays_open_when_its_incident_is_decided_again(served, marks,  # noqa: F811
                                                                         url):
    """The record opened, the pointer elsewhere; the same incident is decided again (held) and
    a live refresh merges it in. The row the person opened is still the one drawn, open, once,
    with the incident's newest outcome on its line, and nothing new is counted. Before C2850 it
    was removed and a closed row drawn in its place."""
    srv, b = served
    did = marks["decision"]
    _start(b, srv, url, did)
    _move_to(b, 2, 2)
    _later_held(marks, same_incident=True)
    _refresh(b)
    got = _the_row(b, did)
    assert got["line"].startswith("Self-healing (dry run): r3 held"), f"{url}: {got}"
    got.pop("line")
    assert got == {"drawn": 1, "same": True, "open": True, "hidden": False, "note": ""}, \
        f"{url}: {got}"


@pytest.mark.parametrize("url", PAGES)
def test_c2850_the_pointed_row_stays_put_then_goes_to_its_place(served, marks, url):  # noqa: F811
    """The record opened and the pointer on Right; the same incident is decided again (held)
    and a live refresh merges it in, its row now sorting elsewhere. While the pointer is on
    Right, Right does not move and the record is drawn once, in the row the person opened
    (before C2850 the old row was kept and a second row drawn beside it); once the pointer
    leaves, that same row, still open, is where the server draws it, the rows in the server's
    order."""
    srv, b = served
    did = marks["decision"]
    region = _start(b, srv, url, did)
    aim = b.js(f"var r = {_card(did)}.querySelector('{RIGHT}').getBoundingClientRect();"
               " return {x: r.left + r.width / 2, y: r.top + r.height / 2}")
    _move_to(b, aim["x"], aim["y"])
    _later_held(marks, same_incident=True)
    _refresh(b)
    moved = b.js(f"var c = {_card(did)}; var r = c ? c.querySelector('{RIGHT}') : null;"
                 " if (!r) return null; var box = r.getBoundingClientRect();"
                 " return Math.abs(box.top + box.height / 2 - arguments[0])", aim["y"])
    assert moved is not None and moved < 1, f"{url}: Right is gone or moved: {moved}"
    got = _the_row(b, did)
    got.pop("line")
    assert got == {"drawn": 1, "same": True, "open": True, "hidden": False, "note": ""}, \
        f"{url}: {got}"
    # The server's order now, read from the region's own address (no merge involved).
    served_order = b.js(
        "var r = document.getElementById(arguments[0]);"
        " return fetch(r.getAttribute('hx-get'), {credentials: 'same-origin'})"
        ".then(function (x) { return x.text(); }).then(function (html) {"
        " var d = new DOMParser().parseFromString(html, 'text/html'), out = [];"
        " d.querySelectorAll('details.tl-row').forEach(function (e) {"
        " if (!e.parentNode.closest('details.tl-row')) out.push(e.id); }); return out; })",
        region)
    row = b.js("return window.__row.id")
    assert row in served_order, f"{url}: {row} not in {served_order}"
    assert b.js(f"return {ROWS}", region) != served_order, \
        f"{url}: the row sorts where it was drawn, so nothing here tests its move"
    _move_to(b, 2, 2)
    try:
        b.wait_for(f"return JSON.stringify({ROWS}) === arguments[1] && {SETTLED}", 10, region,
                   json.dumps(served_order, separators=(",", ":")))
    except AssertionError:
        raise AssertionError(f"{url}: the rows are not in the server's order once the pointer "
                             f"left: {b.js(f'return {ROWS}', region)} against {served_order}")
    got = _the_row(b, did)
    assert got["line"].startswith("Self-healing (dry run): r3 held"), f"{url}: {got}"
    got.pop("line")
    assert got == {"drawn": 1, "same": True, "open": True, "hidden": False, "note": ""}, \
        f"{url}: {got}"
