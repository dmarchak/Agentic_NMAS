"""Recently cleared (C1319, Core 1.0's K27; board recently-cleared): Needs attention's rows that
went away, from its record (C1192, modules/attention_record.py), on a screen of their own (the
operator, 2026-10-18), and which rows were open at a moment, at what level (C2703).

Held here: the page's counts by how each row cleared are the record's own (compared against
`attention_record.view` over the stored record, never only what the page drew), its groups and
filters, the moment's rows and their levels, a level not known said as that, the record's own
states (nothing sighted yet, unreadable), a time that cannot be read, and the region's own
route redrawing on Needs attention's announcement. The record's writes are the real
`attention_record.observe`, at planted times.
"""

import html as html_mod
import re
import time

import pytest

from modules import attention_record as AR

NOW = time.time()
SOURCES = ("reachability", "adjacencies", "publication", "loki", "drift")


def _row(source, key, what, level="warning", devices=(), clears_at=None):
    return {"id": f"{source}:{key}", "source": source, "kind": "k", "what": what,
            "level": level, "devices": list(devices), "clears_at": clears_at, "attached": []}


def _result(rows=(), acknowledged=()):
    return {"rows": list(rows), "acknowledged": list(acknowledged),
            "sources": [{"source": s, "state": "read"} for s in SOURCES]}


def plant(now=None):
    """Needs attention's record after five sightings around *now* (5 h to 3 h before it): an
    unreachable device resolved, an OSPF neighbour turned critical and resolved, a publication
    row acknowledged, Loki's row cleared by its time, and a drift row still open."""
    now = NOW if now is None else now
    t0 = now - 5 * 3600
    ssh = _row("reachability", "edge1", "edge1 is unreachable by SSH", "danger", ["edge1"])
    ospf = _row("adjacencies", "core2", "core2's OSPF neighbour 192.0.2.7 is down",
                devices=["core2"])
    push = _row("publication", "Lab", "1 commit(s) on Lab not pushed to origin")
    loki = _row("loki", "answer", "Loki has not answered for 6 min",
                clears_at=AR._iso(t0 + 600))                              # noqa: SLF001
    drift = _row("drift", "core2", "core2 has drifted from its saved config",
                 devices=["core2"])
    AR.observe(_result([ssh, ospf, push, loki]), now=t0)
    AR.observe(_result([dict(ospf, level="danger"), push, loki]), now=t0 + 120)
    AR.observe(_result([loki], acknowledged=[{"id": "publication:Lab", "by": "a@example.invalid",
                                              "why": "a planned push freeze"}]), now=t0 + 300)
    AR.observe(_result([]), now=t0 + 900)
    AR.observe(_result([drift]), now=now - 3 * 3600)
    AR.flush()
    return t0


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config.DATA_DIR", str(tmp_path))
    monkeypatch.setattr("modules.nsot.receipts.read",
                        lambda list_name, device="", limit=50: {"state": "absent", "rows": []})
    yield tmp_path


def _get(path):
    import app as A
    r = A.app.test_client().get(path)
    assert r.status_code == 200, (path, r.status_code)
    return r.get_data(as_text=True)


def _text(html):
    return html_mod.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))


def _counts(html):
    return dict((how, int(n)) for n, how in re.findall(
        r"<span><b>(\d+)</b>(resolved|by time|acknowledged)</span>", html))


def _want(**kw):
    """The record's own counts for these filters, in the page's words: `attention_record.view`
    over the stored record, read apart from the page."""
    got = AR.view(AR.read(), time.time(), **kw)["counts"]
    return {"resolved": got["resolved"], "by time": got["time"],
            "acknowledged": got["acknowledged"]}


def _local(epoch):
    """A moment as the date-time picker sends it, in the host's own zone (no viewer's zone is
    kept in these tests, so `routes.v2.viewer_zone` answers the host's)."""
    return time.strftime("%Y-%m-%dT%H:%M", time.localtime(epoch))


class TestThePage:
    def test_c1319_counts_by_how_each_row_cleared_are_the_records(self, data):
        plant()
        html = _get("/v2/attention/cleared")
        want = AR.view(AR.read(), time.time())["counts"]
        assert want == {"resolved": 2, "time": 1, "acknowledged": 1}
        assert _counts(html) == {"resolved": want["resolved"], "by time": want["time"],
                                 "acknowledged": want["acknowledged"]}
        text = _text(html)
        assert "4 rows cleared" in text
        assert "edge1 is unreachable by SSH" in text and "core2's OSPF neighbour" in text
        assert "Acknowledged by a: a planned push freeze" in text
        assert "core2 has drifted" not in text, "a row still open has not cleared"

    def test_c1319_a_row_that_turned_critical_says_when_on_its_level(self, data):
        t0 = plant()
        html = _get("/v2/attention/cleared")
        row = re.search(r'data-cleared-row="adjacencies:core2">(.*?)</div>', html, re.S).group(1)
        (life,) = [c for c in AR.read()["doc"]["cleared"] if c["id"] == "adjacencies:core2"]
        assert life["levels"] == [{"at": AR._iso(t0 + 120), "from": "warning",  # noqa: SLF001
                                   "to": "danger"}]
        assert "Critical</span>" in row and 'title="Warning to Critical at ' in row

    def test_c1319_the_filters_narrow_the_counts(self, data):
        plant()
        assert _want(level="danger") == {"resolved": 2, "by time": 0, "acknowledged": 0}
        assert _counts(_get("/v2/attention/cleared?level=danger")) == _want(level="danger")
        assert _want(q="core2") == {"resolved": 1, "by time": 0, "acknowledged": 0}
        assert _counts(_get("/v2/attention/cleared?q=core2")) == _want(q="core2")
        assert _counts(_get("/v2/attention/cleared?level=nonsense")) == _want() == {
            "resolved": 2, "by time": 1, "acknowledged": 1}, "an unknown level filters nothing"

    def test_c1319_a_range_that_holds_none_says_so(self, data):
        plant(now=NOW - 2 * 86400)
        html = _get("/v2/attention/cleared")
        assert AR.view(AR.read(), time.time())["groups"] == []
        assert "No row cleared last 24 hours" in _text(html)
        assert _counts(_get("/v2/attention/cleared?range=7d")) == _want(range_key="7d")
        assert _want(range_key="7d")["resolved"] == 2

    def test_c1319_a_group_draws_its_first_page_then_show_them(self, data, monkeypatch):
        monkeypatch.setattr(AR, "GROUP_PAGE", 1)
        plant()
        html = _get("/v2/attention/cleared")
        assert "1 more" in _text(html) and "show=resolved" in html
        opened = _get("/v2/attention/cleared?show=resolved")
        shown = sum(len(g["rows"]) for g in AR.view(AR.read(), time.time())["groups"])
        whole = sum(len(g["rows"]) for g in AR.view(AR.read(), time.time(),
                                                    show="resolved")["groups"])
        assert (shown, whole) == (3, 4), "each group's first; then resolved whole"
        assert html.count('data-cleared-row="') == shown
        assert opened.count('data-cleared-row="') == whole


class TestOpenAtAMoment:
    def test_c2703_the_rows_open_then_with_their_level_then(self, data):
        t0 = plant()
        when = t0 + 180                    # the neighbour critical, the push and Loki open
        html = _get(f"/v2/attention/cleared?at={_local(when)}")
        minute = when - when % 60
        then = AR.at(AR.read()["doc"], minute)
        assert [r["id"] for r in then] == ["adjacencies:core2", "loki:answer",
                                           "publication:Lab"]
        text = _text(html)
        assert "3 rows were open at" in text and "1 critical, 2 warning" in text

    def test_c2703_a_level_the_record_cannot_know_is_said(self, data):
        plant()
        doc = AR.read()["doc"]
        for life in doc["cleared"]:
            life.pop("levels", None), life.pop("levels_since", None)
        (data / AR.FILE).write_text(AR.encode(doc), encoding="utf-8")
        t0 = NOW - 5 * 3600
        html = _get(f"/v2/attention/cleared?at={_local(t0 + 180)}")
        then = AR.at(AR.read()["doc"], t0 + 180 - (t0 + 180) % 60)
        unknown = [r["id"] for r in then if not r["level_kept"]]
        assert unknown == ["adjacencies:core2", "loki:answer", "publication:Lab"]
        assert f"{len(unknown)} at a level not known" in _text(html)
        assert html.count(">Not known<") == len(unknown)

    def test_c2703_a_time_that_cannot_be_read_is_said(self, data):
        plant()
        html = _get("/v2/attention/cleared?at=yesterday")
        assert AR.read()["state"] == "read", "a refused moment leaves the record as it was"
        assert "'yesterday' is not a time this reads" in _text(html)
        drawn = html.count('data-cleared-row="')
        assert drawn == sum(len(g["rows"]) for g in AR.view(AR.read(), time.time())["groups"]), \
            "the moment refused, the range is still drawn, and no moment's rows"

    def test_c2703_a_moment_before_the_record_says_so(self, data):
        t0 = plant()
        html = _get(f"/v2/attention/cleared?at={_local(t0 - 86400)}")
        moment = AR.view(AR.read(), time.time(), at_epoch=t0 - 86400)["at"]
        assert moment["rows"] == [] and moment["before_record"]
        assert "0 rows were open at" in _text(html)
        assert "before the record's first sighting" in _text(html)


class TestTheRecordsStates:
    def test_c1319_nothing_sighted_yet(self, data):
        text = _text(_get("/v2/attention/cleared"))
        assert AR.read()["state"] == "absent", "the page's read wrote no record"
        assert "Nothing sighted yet" in text

    def test_c1319_an_unreadable_record_is_said_never_an_empty_list(self, data):
        (data / AR.FILE).write_text("{not json", encoding="utf-8")
        text = _text(_get("/v2/attention/cleared"))
        assert AR.read()["state"] == "unreadable", "the page's read left the record as it was"
        assert "The record could not be read" in text and "rows cleared" not in text


class TestItRedrawsItself:
    def test_c1319_the_region_reads_again_on_needs_attentions_announcement(self, data):
        plant()
        page = _get("/v2/attention/cleared?level=danger")
        region = _get("/v2/attention/cleared/list?range=24h&level=danger")
        assert 'hx-trigger="nmas:attention from:body"' in page
        assert "/v2/attention/cleared/list?" in page and "level=danger" in page
        assert _want(level="danger") == {"resolved": 2, "by time": 0, "acknowledged": 0}
        assert _counts(region) == _counts(page) == _want(level="danger")

    def test_c1319_needs_attention_links_it_on_home_and_system_health(self, data, monkeypatch):
        from modules import attention
        monkeypatch.setattr("modules.attention.needs_attention",
                            lambda sources=None: attention.assemble([]))
        plant()
        for path in ("/v2/", "/v2/system-health"):
            link = re.search(r'att-cleared-link"><a href="(/v2/attention/cleared[^"]*)"',
                             _get(path))
            assert link, path
            followed = _get(html_mod.unescape(link.group(1)))
            assert _want() == {"resolved": 2, "by time": 1, "acknowledged": 1}
            assert _counts(followed) == _want(), (path, "the link opens the record's page")
