"""No v2 action goes quiet (C385, C388).

C385: Credentials' "Export the record…" and "Check a break-glass file…" did nothing on the
host. Both sat inside `#bg-record`, whose `hx-select="#bg-record"` (for its own refresh) htmx
passes down, so each answer was filtered to nothing and an empty slot swapped in. The third
occurrence of the shape (C338 was History's Baselines card). Two checks end the class:

- STRUCTURAL, over every v2 template: an element that makes a request (hx-get, hx-post, …)
  inside an ancestor carrying hx-select fails unless it sets its own hx-select or an ancestor
  between them disinherits it; and the shape itself, an element carrying hx-select passes
  nothing down (`hx-disinherit` naming hx-select, or `*`), so what reaches it through an
  include, a macro or a script cannot inherit it either.
- AT RUN TIME (C388), in `static/js/nmas_v2.js`: a selection matching nothing, an answer that
  is not a drawn fragment (a 4xx or 5xx of JSON, a whole error page) and a request with no
  answer each say "Couldn't load: <why>" in place, keeping what the target showed; a drawn
  refusal (an HTML fragment, whatever its status) is the server's answer and is drawn.
"""
import json
import os
import re
from html.parser import HTMLParser

import dukpy
import pytest

from tests.source_index import tracked
from tests.test_credentials_v2 import page  # noqa: F401  (the lab with a list and its record)
from tests.test_breakglass_export import lab  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")
REQUESTS = ("hx-get", "hx-post", "hx-put", "hx-patch", "hx-delete")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
        "track", "wbr"}


def _neutral(src):
    """The template as markup: comments and statements gone, every expression one word (an
    expression's quotes would otherwise end the attribute holding it)."""
    def kept(word):
        # Each removed piece leaves its newlines, so a parser's line is the template's (C4251).
        return lambda m: word + "\n" * m.group(0).count("\n")
    src = re.sub(r"\{#.*?#\}", kept(""), src, flags=re.S)
    src = re.sub(r"\{%.*?%\}", kept(""), src, flags=re.S)
    return re.sub(r"\{\{.*?\}\}", kept("X"), src, flags=re.S)


def _get(attrs, name):
    """An htmx attribute's value (its data- form too); None when absent."""
    for key in (name, "data-" + name):
        if key in attrs:
            return attrs[key] or ""
    return None


def _covers(disinherit):
    return disinherit is not None and (disinherit.strip() == "*" or "hx-select" in disinherit.split())


class _Scan(HTMLParser):
    """Each requesting element's inherited hx-select, resolved as htmx 2 resolves it (its own,
    else the nearest ancestor's, stopped by an hx-disinherit naming it), and each element
    carrying hx-select that passes it down."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.inherits, self.passes_down, self.requests = [], [], [], 0

    def _element(self, tag, attrs):
        a = {k: v for k, v in attrs}
        line = self.getpos()[0]
        own = _get(a, "hx-select")
        if own not in (None, "unset") and not _covers(_get(a, "hx-disinherit")):
            self.passes_down.append((line, tag, own))
        if any(_get(a, r) is not None for r in REQUESTS):
            self.requests += 1
            if own is None:
                for anc_line, anc_tag, anc in reversed(self.stack):
                    if _covers(_get(anc, "hx-disinherit")):
                        break
                    sel = _get(anc, "hx-select")
                    if sel is not None:
                        if sel != "unset":
                            self.inherits.append((line, tag, anc_line, sel))
                        break
        return line, a

    def handle_starttag(self, tag, attrs):
        line, a = self._element(tag, attrs)
        if tag not in VOID:
            self.stack.append((line, tag, a))

    def handle_startendtag(self, tag, attrs):
        self._element(tag, attrs)

    def handle_endtag(self, tag):
        if any(t == tag for _l, t, _a in self.stack):
            while self.stack and self.stack.pop()[1] != tag:
                pass


def scan(src):
    s = _Scan()
    s.feed(_neutral(src))
    s.close()
    return s


def _templates():
    return tracked(V2, suffix=".html")


class TestTheScanFindsTheShape:
    """The scan, on planted markup whose answer is known without it."""

    def test_a_link_inside_a_selecting_card_inherits_it(self):
        s = scan('<section id="r" hx-get="/r" hx-select="#r">\n<div>'
                 '<a hx-get="/export" hx-target="#op">Export</a></div></section>')
        assert [(t, sel) for _l, t, _al, sel in s.inherits] == [("a", "#r")]
        assert [sel for _l, _t, sel in s.passes_down] == ["#r"]

    def test_the_card_as_it_was_on_the_host_is_found(self):
        """C385's markup, the record's own lines with its Jinja."""
        src = ('<section class="op-card{{ " op-ok" if s else " op-muted" }}" id="bg-record" '
               'hx-get="{{ url_for(\'v2.credentials\', list=list_name) }}" hx-select="#bg-record"\n'
               '  hx-trigger="nmas:job_health from:body" hx-swap="outerHTML"{% if oob %} '
               'hx-swap-oob="true"{% endif %}>\n  <div class="op-hd"><h2>x</h2>\n'
               '    <div class="op-hd-actions"><a class="btn" href="/x" hx-get="{{ u }}" '
               'hx-target="#bg-op" hx-swap="innerHTML">Export the record…</a>{{ how() }}'
               '<a class="btn" hx-get="{{ c }}" hx-target="#bg-op">Check…</a></div></div>\n</section>')
        assert len(scan(src).inherits) == 2

    @pytest.mark.parametrize("markup", [
        '<section hx-get="/r" hx-select="#r" hx-disinherit="*"><a hx-get="/e">E</a></section>',
        '<section hx-get="/r" hx-select="#r" hx-disinherit="hx-target hx-select"><a hx-get="/e">E</a></section>',
        '<section hx-select="#r" hx-disinherit="*"><div hx-disinherit="*"><a hx-post="/e">E</a></div></section>',
        '<section hx-select="#r" hx-disinherit="*"><a hx-get="/help" hx-select="unset">?</a></section>',
    ])
    def test_its_own_select_or_a_disinherit_stops_it(self, markup):
        assert scan(markup).inherits == []

    def test_a_disinherit_between_stops_it_but_the_card_still_passes_down(self):
        s = scan('<section hx-select="#r"><div hx-disinherit="*"><a hx-get="/e">E</a></div></section>')
        assert s.inherits == [] and len(s.passes_down) == 1

    def test_a_disinherit_naming_something_else_does_not(self):
        s = scan('<section hx-select="#r" hx-disinherit="hx-target"><a hx-get="/e">E</a></section>')
        assert len(s.inherits) == 1 and len(s.passes_down) == 1

    def test_a_closed_card_passes_nothing_to_what_follows(self):
        assert scan('<section hx-select="#r" hx-disinherit="*"></section><a hx-get="/e">E</a>'
                    '<div hx-select="#d" hx-disinherit="*"></div>').inherits == []


class TestEveryV2Template:
    def test_the_population(self):
        """A floor under what the scan reads, so a scan that read nothing cannot pass."""
        files = _templates()
        assert len(files) >= 50, files
        requests = sum(scan(open(f, encoding="utf-8").read()).requests for f in files)
        assert requests >= 70, requests      # 73 on 2026-10-03, by the scan and by a grep

    def test_no_request_inherits_a_select(self):
        found = []
        for path in _templates():
            for line, tag, anc_line, sel in scan(open(path, encoding="utf-8").read()).inherits:
                found.append(f"{os.path.relpath(path, ROOT)}:{line}: <{tag}> inherits "
                             f"hx-select={sel!r} from line {anc_line}; its answer is filtered "
                             "to that and may swap in nothing (C385)")
        assert not found, ("set the element's own hx-select, or hx-disinherit on the container:\n"
                           + "\n".join(found))

    def test_every_selecting_element_passes_nothing_down(self):
        found = []
        for path in _templates():
            for line, tag, sel in scan(open(path, encoding="utf-8").read()).passes_down:
                found.append(f"{os.path.relpath(path, ROOT)}:{line}: <{tag} hx-select={sel!r}> "
                             "without hx-disinherit naming hx-select (or *)")
        assert not found, ("what reaches it by an include, a macro or a script would inherit "
                           "it:\n" + "\n".join(found))


# ------------------------------------------------------------ the words, in duktape

def _eval(expr):
    with open(os.path.join(ROOT, "static", "js", "nmas_v2.js"), encoding="utf-8") as fh:
        js = fh.read()
    return json.loads(dukpy.evaljs("var window = {};\n" + js +
                                   f"\nJSON.stringify(window.NMAS_V2.{expr});"))


class TestTheWords:
    def test_a_drawn_fragment_is_the_servers_answer(self):
        assert _eval("isFragment('<section>No list</section>', 'text/html; charset=utf-8')") is True
        assert _eval("isFragment('Refused: the hash moved', 'text/html')") is True

    @pytest.mark.parametrize("body,ctype", [
        ('{"ok": false}', "application/json"),
        ("<!doctype html><title>500</title>", "text/html"),
        ("<html><body>x</body></html>", "text/html"),
        ("   ", "text/html"),
        ("", "text/html"),
    ])
    def test_anything_else_is_not(self, body, ctype):
        assert _eval(f"isFragment({json.dumps(body)}, {json.dumps(ctype)})") is False

    def test_why_comes_from_the_answer(self):
        got = _eval("failWords(404, 'NOT FOUND', JSON.stringify({ok: false, error: 'There is no "
                    "device list named X.'}), 'application/json')")
        assert got == "There is no device list named X. (HTTP 404 NOT FOUND)"
        got = _eval("failWords(500, 'INTERNAL SERVER ERROR', '<!doctype html>\\n<title>500 "
                    "Internal Server Error</title>', 'text/html')")
        assert got == ("500 Internal Server Error "
                       "(HTTP 500 INTERNAL SERVER ERROR)")
        assert _eval("couldntWords('the 6-hour view', false)") == "Couldn't load the 6-hour view."

    @pytest.mark.parametrize("status,said,words", [
        # A refusal a retry will not change: its words, without the status code (on hover).
        (409, "'W3 walk' was deleted at 2026-10-17 18:02 UTC (HTTP 409 CONFLICT)",
         "'W3 walk' was deleted at 2026-10-17 18:02 UTC"),
        (404, "There is no device list named X. (HTTP 404 NOT FOUND)",
         "There is no device list named X."),
        # Anything a retry may change, or with no words of the server's: none.
        (429, "Too many requests (HTTP 429)", ""),
        (408, "Request timeout (HTTP 408)", ""),
        (500, "500 Internal Server Error (HTTP 500 INTERNAL SERVER ERROR)", ""),
        (503, "the server answered HTTP 503", ""),
        (409, "the server answered HTTP 409 CONFLICT", ""),
    ])
    def test_c1119_a_refusal_says_its_words_and_a_failure_does_not(self, status, said, words):
        """C1119: a stale tab's refused preview drew "Couldn't load this card" and Try again,
        the reason ("'W3 walk' was deleted at …") only on hover. A 4xx the server gave words for
        is a refusal a retry will not change: its words are drawn and Try again is not."""
        assert _eval(f"refusalWords({status}, {json.dumps(said)})") == words
        assert _eval("couldntWords('', true)") == "Couldn't load this card."
        assert _eval("couldntWords('', false)") == "Couldn't load this view."
        assert _eval("failWords(502, 'Bad Gateway', '', 'text/plain')") == \
            "the server answered HTTP 502 Bad Gateway"


# ------------------------------------------------------------ in a real browser

PROBE = ('<div id="probe"><div id="probe-sel">'
         '<a id="probe-a" hx-select="#nothing-here" hx-get="/v2/help/credentials/panel" hx-target="#probe-out" '
         'hx-swap="innerHTML">a</a></div>'
         '<a id="probe-json" hx-get="/v2/credentials?list=No-Such-List" hx-target="#probe-out" '
         'hx-swap="innerHTML">b</a>'
         '<a id="probe-page" hx-get="/v2/no-such-page" hx-target="#probe-out" '
         'hx-swap="innerHTML">c</a>'
         '<a id="probe-frag" hx-get="/v2/help/no-such-page/panel" hx-target="#probe-out" '
         'hx-swap="innerHTML">d</a>'
         '<a id="probe-ok" hx-get="/v2/help/credentials/panel" hx-target="#probe-out" '
         'hx-swap="innerHTML">e</a>'
         '<div id="probe-out"><p id="kept">what it showed</p></div></div>')


def test_a_real_browser_says_couldnt_load_in_place(page):
    """Each failure in place, over what the target showed; then a good answer clears it."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from tests.test_credentials_v2 import LIST
    # What a person reads, then the technical reason on hover (C409).
    words = ("var n = document.querySelector('#probe-out [data-couldnt] p');"
             "return n ? n.textContent + ' | ' + n.title : ''")
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(f"/v2/credentials?list={LIST}"))
            b.wait_for("return window.htmx && window.Alpine && document.querySelector('#bg-record')")

            def probe(which):
                b.js("var old = document.getElementById('probe'); if (old) old.remove();"
                     "document.querySelector('main').insertAdjacentHTML('afterbegin', arguments[0]);"
                     "htmx.process(document.getElementById('probe'));", PROBE)
                b.js(f"document.getElementById('{which}').click();")

            probe("probe-a")
            b.wait_for(words + ".indexOf('nothing matching #nothing-here') >= 0", 10)
            assert b.js("return !!document.getElementById('kept')"), "what it showed is kept"

            # The technical failure above keeps Try again; a refusal (C1119) says its words in
            # the card, its code on hover, and offers no Try again.
            again = ("var b = document.querySelector('#probe-out [data-couldnt] button');"
                     "return b ? !b.hidden : null")
            assert b.js(again) is True
            probe("probe-json")
            b.wait_for(words + ".indexOf('There is no device list named') >= 0", 10)
            assert "HTTP 404" in b.js(words)
            assert b.js("return document.querySelector('#probe-out [data-couldnt] p')"
                        ".textContent").startswith("Couldn't load this view. There is no device")
            assert b.js(again) is False

            probe("probe-page")
            b.wait_for(words + ".indexOf(\"Couldn't load\") >= 0", 10)
            assert "404" in b.js(words) and b.js("return !!document.getElementById('kept')")

            probe("probe-frag")      # a drawn refusal, status 404: drawn, never "couldn't load"
            b.wait_for("return !document.getElementById('kept') && "
                       "document.querySelector('#probe-out').textContent.trim().length > 0", 10)
            assert not b.js(words)

            probe("probe-a")
            b.wait_for(words + ".length > 0", 10)
            b.js("document.getElementById('probe-ok').click();")
            b.wait_for("return !document.querySelector('#probe-out [data-couldnt]') && "
                       "!document.getElementById('kept')", 10)
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


# ------------------------------------------- a refusal never takes a live region away (C2204)

class TestALiveRegionIsKept:
    """C2204: C2203 found SDN › Responses' refusals replacing the live region they targeted (the
    region and its listener gone, the page never redrawn); the survey of 2026-12-24 found 115
    v2 controls swapping outerHTML onto a region that listens for announcements, across 35
    regions, so the shape is guarded once, in the page's script, not per route."""

    @pytest.mark.parametrize("trigger, style, ids, loses", [
        ("nmas:sdn from:body", "outerHTML", ["note"], True),
        ("load, nmas:alerts from:body", "outerHTML", [], True),
        ("nmas:sdn from:body", "outerHTML", ["sdn", "note"], False),   # the region answered
        ("nmas:sdn from:body", "innerHTML", [], False),               # the region stays
        ("nmas:sdn from:body", "afterend", [], False),                # put beside already
        ("click", "outerHTML", [], False),                            # no live listener
        ("", "outerHTML", [], False),
    ])
    def test_the_check(self, trigger, style, ids, loses):
        got = _eval(f"losesLiveRegion('sdn', {json.dumps(trigger)}, {json.dumps(style)}, "
                    f"{json.dumps(ids)})")
        assert got is loses

    def test_no_region_id_is_never_a_loss(self):
        assert _eval("losesLiveRegion('', 'x from:body', 'outerHTML', [])") is False


LIVE_PROBE = ('<div id="probe"><div id="probe-live" hx-get="/v2/help/credentials/panel" '
              'hx-trigger="nmas:probe from:body" hx-swap="outerHTML">'
              '<p id="probe-kept">what it showed</p>'
              '<a id="probe-refused" hx-get="/v2/help/no-such-page/panel" '
              'hx-target="#probe-live" hx-swap="outerHTML">refused</a></div></div>')


def test_c2204_a_real_browser_draws_a_refusal_beside_a_live_region(page):
    """A refusal (a drawn 404 fragment) aimed outerHTML at a region that listens for an
    announcement is drawn after the control that asked; the region, its listener and what it
    showed stay."""
    from tests import browser
    ok, why = browser.available()
    if not ok:
        pytest.skip(f"no real browser here ({why})")
    import app as A
    from tests.test_credentials_v2 import LIST
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b.go(srv.url(f"/v2/credentials?list={LIST}"))
            b.wait_for("return window.htmx && window.Alpine && document.querySelector('#bg-record')")
            b.js("document.querySelector('main').insertAdjacentHTML('afterbegin', arguments[0]);"
                 "htmx.process(document.getElementById('probe'));", LIVE_PROBE)
            b.js("document.getElementById('probe-refused').click();")
            b.wait_for("var a = document.getElementById('probe-refused');"
                       "return a && a.nextSibling && a.parentNode.textContent.length > "
                       "'what it showedrefused'.length", 10)
            assert b.js("return !!document.getElementById('probe-live') && "
                        "!!document.getElementById('probe-kept')"), "the region is kept"
            assert b.js("return document.getElementById('probe-live')"
                        ".getAttribute('hx-trigger')") == "nmas:probe from:body"
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()


def _device_op_requests(text: str) -> tuple:
    """``(rereads, posts)`` of one template, parsed: each element re-reading ``#device-op`` on
    a person's change, and each posting into it, as ``(line, hx-sync or "")``."""
    rereads, posts = [], []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if a.get("hx-target") != "#device-op":
                return
            if a.get("hx-get") and "change" in (a.get("hx-trigger") or ""):
                rereads.append((self.getpos()[0], a.get("hx-sync") or ""))
            if a.get("hx-post"):
                posts.append((self.getpos()[0], a.get("hx-sync") or ""))

    P().feed(text)
    return rereads, posts


def test_c4666_a_confirm_pressed_while_its_card_reads_again_is_never_orphaned():
    """C4666 (C1557's survey, its unread part): a card that reads itself again when a person
    changes a choice (Revert's commit, Retry's, Retire's reason, Restore's moment, Diagnose's
    runbook) holds a confirm posting into the same ``#device-op``. Changed, then confirmed
    before the read answers, the read's answer replaced the card and the confirm's answer, the
    commit or the restore it started, landed on the detached card and was never drawn. Each
    such card holds one request slot, as Deploy's has: a re-read on change is dropped while a
    request is in flight there, and a post replaces whatever is in flight."""
    cards, problems = [], []
    for path in tracked("templates/v2", suffix=".html"):
        with open(path, encoding="utf-8") as fh:
            rereads, posts = _device_op_requests(fh.read())
        if not rereads:
            continue
        name = os.path.basename(path)
        cards.append(name)
        for line, sync in rereads:
            if not sync.startswith(("closest .op-card:", "closest section:")):
                problems.append(f"{name}:{line} re-reads #device-op on change, hx-sync {sync!r}")
        for line, sync in posts:
            if sync not in ("closest .op-card:replace", "closest section:replace"):
                problems.append(f"{name}:{line} posts into #device-op, hx-sync {sync!r}")
    assert len(cards) >= 6, cards
    assert not problems, "\n".join(problems)
    planted = ('<form hx-get="/a" hx-trigger="change" hx-target="#device-op"></form>'
               '<button hx-post="/b" hx-target="#device-op"></button>')
    assert _device_op_requests(planted) == ([(1, "")], [(1, "")])
