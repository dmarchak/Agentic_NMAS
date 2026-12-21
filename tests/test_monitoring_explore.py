"""Monitoring › Explore (the UX fork's step 10b, board monitoring-explore, self-signed under the
Phase 7 mode on the interface proposal the operator approved 2026-12-03: "Explore asks
questions as a sentence ... with PromQL behind a Code switch").

The metrics and logs builders keep their addresses under History › Query and draw Monitoring's
heading and tabs, Explore current; the metrics builder leads with its question as a sentence,
`history_promq.sentence`, the builder's own choices read back one slot per row, each slot
opening its row. Fed by the builder tests' stand-in for Prometheus over the lab's captures
(tests/test_history_ask_metrics.py, `web`).
"""

import re
from html import unescape

import pytest

from modules import history_promq as P
from tests.test_history_ask_metrics import BOARD, web  # noqa: F401 (the fixture)


def _wrote_nothing(tmp_path):
    """The page is a read: the network's folder holds nothing it wrote."""
    return list((tmp_path / "lab").iterdir()) == []


def _out(**spec):
    """`sentence`'s input as `view` gives it: the spec, the range's words and the preset."""
    s = dict(P.DEFAULTS, **spec)
    words = P.RANGES.get(s["range"], ("", 0))[0]
    return {"s": s, "range": {"words": f"the last {words}"}, "preset_on": P.preset_on(s)
            if s["m"] else ""}


def _slots(out):
    return {x["key"]: (x["words"], x["chosen"]) for x in P.sentence(out)}


def _get(web, path, **qs):
    """*path* as the person sees it: the metrics builder's page draws the builder's starting
    slot, asked once the page has drawn (C3166, tests/starting_slot.py)."""
    from tests import starting_slot
    qs.setdefault("list", "Lab")
    r = web.get(path, query_string=qs)
    assert r.status_code == 200, r.status_code
    html = r.get_data(as_text=True)
    if starting_slot.slot(html, "lq") is not None:
        asked = web.get(starting_slot.url(html, "lq"), headers={"HX-Request": "true",
                                                                "HX-Trigger": "lq"})
        assert asked.status_code == 200, asked.status_code
        html = starting_slot.swap(html, asked.get_data(as_text=True), "lq")
    return r, unescape(html)


def _sentence(html):
    """``[(word, slot words, href, faint)]`` of the drawn sentence, in order."""
    m = re.search(r'<p class="pq-sentence" data-pq-sentence[^>]*>(.*?)</p>', html, re.S)
    assert m, "no sentence drawn"
    return re.findall(r'<span class="pq-word">([^<]*)</span><a class="pq-slot( faint)?" '
                      r'href="#([^"]+)" data-pq-slot="([^"]+)"[^>]*>([^<]*)</a>', m.group(1))


class TestTheSentence:
    def test_nothing_chosen_reads_as_the_builder_s_defaults(self):
        assert _slots(_out()) == {"what": ("a metric", False), "for": ("every device", False),
                                  "over": ("24 h", False), "by": ("each series", False)}

    def test_its_slots_are_the_builder_s_rows_in_the_sentence_s_order(self):
        got = [(x["word"], x["row"]) for x in P.sentence(_out())]
        assert got == [("Show", "what"), ("for", "dev"), ("over", "range"), ("by", "op")]

    def test_a_start_from_question_reads_in_its_own_words(self):
        spec = next(p for k, _t, _a, p in P.PRESETS if k == "errors")
        slots = _slots(_out(**spec))
        assert slots["what"] == ("Input errors per interface", True)
        assert slots["by"] == ("each series, top 5", True)

    @pytest.mark.parametrize("dev,role,words", [
        (["edge1"], "", "edge1"),
        (["edge1", "edge2"], "", "2 devices"),
        ([], "router", "the router role"),
        (["edge1"], "router", "edge1 in the router role")])
    def test_for_names_the_devices_or_the_role(self, dev, role, words):
        assert _slots(_out(m="ifInErrors", dev=dev, role=role))["for"] == (words, True)

    @pytest.mark.parametrize("ops,words", [
        (["rate:5m", "sum:role"], "role"),
        (["max:device"], "device (max)"),
        (["sum:"], "all together"),
        (["rate:5m"], "each series")])
    def test_by_is_the_last_grouping_s_label(self, ops, words):
        assert _slots(_out(m="ifInErrors", op=ops))["by"][0] == words

    def test_a_range_chosen_is_marked_chosen(self):
        assert _slots(_out(range="7d"))["over"] == ("7 days", True)


class TestThePage:
    def test_the_builder_is_monitoring_s_explore_tab(self, web, tmp_path):
        from modules import csp
        r, html = _get(web, "/v2/history/query/ask/metrics")
        assert r.headers["Content-Security-Policy"] == csp.STRICT_POLICY
        assert re.search(r"<h1>Monitoring · Lab\b", html)
        tabs = re.search(r'<nav class="tabs" aria-label="Monitoring">(.*?)</nav>', html, re.S)
        assert tabs, "Monitoring's tabs not drawn"
        assert re.findall(r'aria-current="page">([^<]+)</a>', tabs.group(1)) == ["Explore"]
        assert re.search(r'href="/v2/history/query/ask/metrics(?:\?list=Lab)?" '
                         r'aria-current="page">Explore', tabs.group(1))
        assert 'aria-label="History"' not in html
        assert _wrote_nothing(tmp_path)

    def test_the_logs_builder_is_under_the_same_tab(self, web, tmp_path):
        _r, html = _get(web, "/v2/history/query/ask/logs")
        tabs = re.search(r'<nav class="tabs" aria-label="Monitoring">(.*?)</nav>', html, re.S)
        assert tabs and re.findall(r'aria-current="page">([^<]+)</a>', tabs.group(1)) == ["Explore"]
        assert 'aria-label="History"' not in html
        assert _wrote_nothing(tmp_path)

    def test_the_sidebar_s_explore_opens_the_builder_and_is_current_there(self, web, tmp_path):
        _r, html = _get(web, "/v2/history/query/ask/metrics")
        assert re.search(r'<a class="nav-item nav-sub active" href="/v2/history/query/ask/'
                         r'metrics[^"]*" aria-current="page">', html)
        assert _wrote_nothing(tmp_path)

    def test_history_s_questions_stay_at_their_address_under_history_s_tabs(self, web, tmp_path):
        _r, html = _get(web, "/v2/history", tab="query")
        assert 'aria-label="History"' in html and 'aria-label="Monitoring"' not in html
        assert _wrote_nothing(tmp_path)

    def test_the_sentence_leads_the_builder_and_reads_its_question(self, web, tmp_path):
        _r, html = _get(web, "/v2/history/query/ask/metrics", **BOARD)
        region = html[html.index('<div id="lq"'):]
        assert region.index("data-pq-sentence") < region.index('aria-label="Build a metrics')
        drawn = _sentence(html)
        assert [(w, k) for w, _f, _h, k, _s in drawn] == [
            ("Show", "what"), ("for", "for"), ("over", "over"), ("by", "by")]
        slots = {k: (s, not f) for _w, f, _h, k, s in drawn}
        # The board's question is the Start-from "Bytes in, per role": said in its words.
        assert slots["what"] == ("Bytes in per role", True)
        assert slots["for"] == ("every device", False)
        assert slots["by"] == ("role", True)
        assert _wrote_nothing(tmp_path)

    def test_each_slot_opens_a_row_the_page_draws(self, web, tmp_path):
        _r, html = _get(web, "/v2/history/query/ask/metrics", **BOARD)
        hrefs = [h for _w, _f, h, _k, _s in _sentence(html)]
        assert hrefs == ["pq-row-what", "pq-row-dev", "pq-row-range", "pq-row-op"]
        for h in hrefs:
            assert len(re.findall(rf'<div class="lq-row" id="{h}">', html)) == 1, h
        assert _wrote_nothing(tmp_path)

    def test_a_choice_made_redraws_the_sentence_with_it(self, web, tmp_path):
        r = web.get("/v2/history/query/ask/metrics/region",
                    query_string=dict(BOARD, list="Lab", role="router", hl="dev"),
                    headers={"HX-Request": "true"})
        assert r.status_code == 200
        slots = {k: s for _w, _f, _h, k, s in _sentence(unescape(r.get_data(as_text=True)))}
        assert slots["for"] == "the router role"
        assert _wrote_nothing(tmp_path)

    def test_monitoring_s_other_tabs_open_explore_at_the_builder(self, web, tmp_path):
        _r, html = _get(web, "/v2/monitoring/coverage")
        tabs = re.search(r'<nav class="tabs" aria-label="Monitoring">(.*?)</nav>', html, re.S)
        assert re.search(r'<a class="tab" href="/v2/history/query/ask/metrics(?:\?list=Lab)?">'
                         r'Explore</a>', tabs.group(1))
        assert _wrote_nothing(tmp_path)
