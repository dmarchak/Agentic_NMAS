"""One time zone per screen (docs/UI_RULES.md; the operator, 2026-11-11: "The card mixes "20:01
UTC" with steps in MST"; 2026-11-12: "The server draws times in the viewer's stored time zone
(a per-person setting like display names, defaulting from the browser on first visit), so no
UTC flashes before the script runs"): every time a v2 template draws for a person goes through
ONE macro, `_macros.clock`, drawn by the server in the viewer's kept zone
(modules/time_zones.py), the zone named once per response, the record's UTC instant on hover
and in ``datetime=``; a verified person with no zone kept sends their browser's once.

The scan parses each template (Jinja's lexer, and an HTML context tracker over the text it
yields), never a substring of prose: in a person's text (outside every attribute, comment and
the browser-written time elements) it refuses an ISO time sliced to its clock (``[11:16]``,
``[11:19]``, ``[5:10]``), an ISO time worded by replacing its ``T`` or ``Z``, and "UTC" set as
a time's suffix (``{{ t }} UTC``, ``~ ' UTC'``). What it leaves: "UTC" in prose about whole UTC
days or a typed field's unit (a time a person TYPES is Phase 2's), and a date cut to ``[:10]``
(which a commit's short hash shares). The words Python builds for a screen are not templates:
tests/test_no_utc_drawn.py reads them on every response the v2 walk receives (C3290)."""

import ast
import json
import os
import re
import stat
import time
from contextlib import contextmanager
from pathlib import Path

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "templates" / "v2"

#: Where an element the browser writes in the viewer's zone is built: `clock` and
#: `clock_option` (every screen, History › Query's answers included since C3291), the viewer's
#: zone with UTC on hover.
BROWSER_WRITTEN = {"data-clock": {"_macros.html"}}

CLOCK_SLICES = {(11, 16), (11, 19), (5, 10)}


class _Html:
    """The HTML context of the next character: text, a tag, an attribute's value, a comment,
    and whether it is inside a browser-written time element."""

    def __init__(self):
        self.state, self.tag, self.inside = "text", "", 0

    def copy(self):
        h = _Html()
        h.state, h.tag, h.inside = self.state, self.tag, self.inside
        return h

    def feed(self, s):
        for ch in s:
            st = self.state
            if st == "text":
                if ch == "<":
                    self.state, self.tag = "tag", ""
            elif st == "comment":
                self.tag = (self.tag + ch)[-3:]
                if self.tag == "-->":
                    self.state = "text"
            elif st in ("dq", "sq"):
                self.tag += ch
                if ch == ('"' if st == "dq" else "'"):
                    self.state = "tag"
            else:  # in a tag
                self.tag += ch
                if self.tag == "!--":
                    self.state, self.tag = "comment", ""
                elif ch == '"':
                    self.state = "dq"
                elif ch == "'":
                    self.state = "sq"
                elif ch == ">":
                    self.close_tag()

    def close_tag(self):
        self.state = "text"
        name = re.match(r"/?[\w-]*", self.tag).group(0).lower()
        if name == "time" and any(a in self.tag for a in BROWSER_WRITTEN):
            self.inside += 1
        elif name == "/time" and self.inside:
            self.inside -= 1

    def where(self):
        if self.state in ("dq", "sq", "tag"):
            return "attribute"
        if self.state == "comment":
            return "comment"
        return "browser-written" if self.inside else "text"


def _ints(tok):
    return int(tok[2]) if tok[1] == "integer" else None


def bare_utc_times(source: str) -> list:
    """Each place *source* draws a bare UTC time for a person, as ``(line, what)``."""
    env = jinja2.Environment()
    toks = list(env.lex(source))
    html, out, i = _Html(), [], 0
    after_expr = False
    while i < len(toks):
        line, kind, val = toks[i]
        if kind == "data":
            if after_expr and html.where() == "text" and re.match(r" UTC\b", val):
                out.append((line, '"UTC" after a time'))
            html.feed(val)
            after_expr = False
        elif kind in ("variable_begin", "block_begin"):
            end = "variable_end" if kind == "variable_begin" else "block_end"
            j, expr = i + 1, []
            while j < len(toks) and toks[j][1] != end:
                # The lexer's raw tokens: its whitespace dropped, a string's quotes read.
                l2, k2, v2 = toks[j]
                if k2 != "whitespace":
                    expr.append((l2, k2, ast.literal_eval(v2) if k2 == "string" else v2))
                j += 1
            if html.where() == "text":
                for k, (l2, k2, v2) in enumerate(expr):
                    if k2 == "string" and re.match(r"\s+UTC\b", v2):
                        out.append((l2, f"{v2!r} as a time's suffix"))
                    if (k2 == "name" and v2 == "replace" and k + 2 < len(expr)
                            and expr[k + 2][1] == "string" and expr[k + 2][2] in ("T", "Z")):
                        out.append((l2, f"an ISO time worded by replace({expr[k + 2][2]!r}, …)"))
                    if (k2 == "operator" and v2 == "[" and k + 4 < len(expr)
                            and expr[k + 2][2] == ":" and expr[k + 4][2] == "]"
                            and (_ints(expr[k + 1]), _ints(expr[k + 3])) in CLOCK_SLICES):
                        out.append((l2, f"an ISO time sliced [{expr[k + 1][2]}:{expr[k + 3][2]}]"))
            # An expression in a person's text may end in a time: a "UTC" right after it is
            # that time's suffix. A block ({% if %}) carries nothing of its own.
            after_expr = kind == "variable_begin" or after_expr
            i = j
        i += 1
    return out


#: A recorded instant by its name (C4538): the record builders key one `at`, `iso` or `<x>_at`
#: (`time.strftime("%Y-%m-%dT%H:%M:%SZ")`, `_iso(...)`), so such a name drawn whole is an ISO
#: UTC time a person reads raw.
INSTANT_NAME = re.compile(r"^(?:at|iso|\w+_at)$")

#: The expressions whose last name reads as an instant and is not one, by template, each with
#: what it is (read from the code that builds it, 2026-12-24). A classification, not an excuse:
#: each names a place, a count, a page or the clock's own fallback, never a time.
PLACES_AND_COUNTS = {
    "_assistant_turn.html": {"row.looking_at": "the page the question was asked on"},
    "_credential_list.html": {
        "c.renew_at": "where the credential is renewed (attention's 'Renew it at …')",
        "c.put_at": "where its new value is put"},
    "_dhcp_view.html": {"at": "a lease's address (the dh-addr cell)"},
    "_macros.html": {"iso": "clock's own fallback for a value it cannot read as an instant"},
    "_save.html": {"s.scope.looked_at": "how many devices the scope looked at"},
    "_sdn_hosts.html": {
        "r.at": "the switch port a host is seen on", "r.netbox_at": "the port NetBox has",
        "h.move.at": "the port a cable moves to", "p.at": "the port a cable runs to"},
}


def instants_drawn_whole(source: str, name: str = "") -> list:
    """Each place *source* (the template *name*) draws a recorded instant whole for a person
    (C4538): ``{{ l.at }}`` with no filter or call, or one cut to its date (``[:10]``, which a
    commit's short hash shares, so it is found by the name it cuts); as ``(line, what)``."""
    toks = list(jinja2.Environment().lex(source))
    html, out, i = _Html(), [], 0
    known = PLACES_AND_COUNTS.get(name, {})
    while i < len(toks):
        line, kind, val = toks[i]
        if kind == "data":
            html.feed(val)
        elif kind in ("variable_begin", "block_begin"):
            end = "variable_end" if kind == "variable_begin" else "block_end"
            j, expr = i + 1, []
            while j < len(toks) and toks[j][1] != end:
                if toks[j][1] != "whitespace":
                    expr.append((toks[j][1], toks[j][2]))
                j += 1
            if kind == "variable_begin" and html.where() == "text" and expr:
                said = "".join(v for _k, v in expr)
                dotted = all(k == "name" or (k, v) == ("operator", ".") for k, v in expr)
                if dotted and INSTANT_NAME.match(expr[-1][1]) and said not in known:
                    out.append((line, f"{said} drawn whole"))
                for k in range(len(expr) - 1):
                    if (expr[k][0] == "name" and INSTANT_NAME.match(expr[k][1])
                            and expr[k + 1] == ("operator", "[")):
                        out.append((line, f"{said}: an instant cut"))
            i = j
        i += 1
    return out


def templates():
    """Every v2 template git tracks (an untracked copy is no program)."""
    from tests import source_index
    return [Path(p) for p in source_index.tracked("templates/v2", suffix=".html")]


class TestTheScanFindsWhatItRefuses:
    """The scan's planted cases: each refused form is found, each form it leaves is left."""

    @pytest.mark.parametrize("src, found", [
        ("<p>at {{ r.at[11:16] }}</p>", 1),
        ("<p>at {{ r.at[11:19] }} UTC</p>", 2),
        ("<p>{{ r.at | replace('T', ' ') }}</p>", 1),
        ("<p>{{ r.at | replace('Z', '') }}</p>", 1),
        ("<p>{{ stamp(c.at, c.at[11:19] ~ ' UTC') }}</p>", 2),
        ("<p>since {{ b.started }} UTC by</p>", 1),
        ("<td>{{ l.at_iso[5:10] }}</td>", 1),
        ('<time datetime="{{ x }}" title="{{ x }}">{{ x[11:16] }} UTC</time>', 2),
        # History › Query's old `when` (C3291): a time drawn in UTC for a script to rewrite.
        ('<time datetime="{{ w.iso }}" data-lq-when="dt">{{ w.words }} UTC</time>', 1),
    ])
    def test_a_bare_utc_time_is_found(self, src, found):
        assert len(bare_utc_times(src)) == found, bare_utc_times(src)

    @pytest.mark.parametrize("src", [
        '<span title="{{ r.at[11:19] }} UTC">x</span>',
        "<p>{{ clock(r.at) }}, summed by UTC day</p>",
        "<p>from {{ x.first_day }} to {{ x.last_day }} (UTC).</p>",
        '<time class="clock" datetime="{{ w.iso }}" data-clock>{{ w.iso[11:16] }} UTC</time>',
        "{#- {{ r.at[11:16] }} UTC -#}<p>{{ sha[:10] }}</p>",
        "<!-- {{ r.at[11:16] }} UTC -->",
        '<input placeholder="2026-11-20 18:00 UTC">',
    ])
    def test_what_is_not_a_drawn_utc_time_is_left(self, src):
        assert bare_utc_times(src) == []

    @pytest.mark.parametrize("src", [
        "<p>Handed over {{ doc.at }} by</p>",
        "<td>{{ n.disabled_at }}</td>",
        "<p>{{ iso }}</p>",
        "<p>on {{ r.committed_at[:10] }}</p>",
        "<p>{{ x.collected_at[0:10] }}</p>",
    ])
    def test_c4538_an_instant_drawn_whole_or_cut_to_its_date_is_found(self, src):
        assert len(instants_drawn_whole(src)) == 1, instants_drawn_whole(src)

    @pytest.mark.parametrize("src, name", [
        ("<p>{{ clock(doc.at) }}</p>", ""),
        ("<p>{{ stamp(r.read_at) }}</p>", ""),
        ('<span title="{{ r.at }}">x</span>', ""),
        ("<p>{{ r.at | times }}</p>", ""),
        ("<p>{{ sha[:10] }}</p>", ""),
        ("{#- {{ r.at }} -#}", ""),
        ("<td>{{ r.at }}</td>", "_sdn_hosts.html"),
    ])
    def test_c4538_an_instant_through_clock_a_hover_or_a_place_is_left(self, src, name):
        assert instants_drawn_whole(src, name) == []


class TestEveryTemplate:
    """Every v2 template, the whole population: none draws a bare UTC time."""

    def test_the_population_is_every_v2_template(self):
        found = templates()
        assert len(found) >= 250, f"{len(found)} templates read under {V2}"
        uses = sum(len(re.findall(r"\bclock\(", p.read_text())) for p in found)
        assert uses >= 100, f"only {uses} calls of the one clock: the conversion went backwards"

    def test_no_template_draws_a_bare_utc_time(self):
        bare = {str(p.relative_to(ROOT)): got for p in templates()
                if (got := bare_utc_times(p.read_text()))}
        assert not bare, ("a time drawn for a person goes through _macros.clock (local time, "
                          "the zone named once, UTC on hover):\n"
                          + "\n".join(f"{f}:{n}: {w}" for f, g in bare.items() for n, w in g))

    def test_c4538_no_template_draws_a_recorded_instant_whole(self):
        """Ten did (2026-12-24: a console server's refused key, a credential's due time, a
        drift check's disabling, the redaction failure, a halt's lift, two SDN collections,
        the heartbeat windows' writing and two hand-overs), each a raw ISO UTC time."""
        whole = {str(p.relative_to(ROOT)): got for p in templates()
                 if (got := instants_drawn_whole(p.read_text(), p.name))}
        assert not whole, ("a recorded instant drawn for a person goes through _macros.clock:\n"
                           + "\n".join(f"{f}:{n}: {w}" for f, g in whole.items() for n, w in g))
        placed = {(f, e) for f, es in PLACES_AND_COUNTS.items() for e in es}
        drawn = {(p.name, e) for p in templates() if p.name in PLACES_AND_COUNTS
                 for e in PLACES_AND_COUNTS[p.name] if "{{ %s }}" % e in p.read_text()}
        assert placed == drawn, ("each place or count named is still drawn there",
                                 placed - drawn)

    def test_the_browser_written_time_is_built_in_its_one_place(self):
        """A template writes ``data-clock`` only in the macro that owns it: every other
        template calls `clock`."""
        stray = []
        for p in templates():
            src = p.read_text()
            for attr, homes in BROWSER_WRITTEN.items():
                for m in re.finditer(r"<(?:time|option)\b[^>]*\b" + attr + r"\b", src):
                    if p.name not in homes:
                        stray.append(f"{p.relative_to(ROOT)}:{src[:m.start()].count(chr(10)) + 1}")
        assert not stray, stray


@contextmanager
def zone(tz):
    was = os.environ.get("TZ")
    os.environ["TZ"] = tz
    time.tzset()
    try:
        yield
    finally:
        if was is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = was
        time.tzset()


def _at(iso: str, tz):
    """*iso* (UTC) as `routes.v2._now` answers it: aware, in *tz*, else the host's zone."""
    from datetime import datetime

    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz)


class TestTheServersWords:
    """`routes.v2.clock_words` outside a request, or for a viewer with no zone kept: the
    instant, the UTC for the hover, and the words in the host's zone, named."""

    def test_an_instant_in_the_hosts_zone_with_utc_kept(self):
        from routes.v2 import clock_words
        with zone("America/Denver"):
            got = clock_words("2026-11-08T19:41:07Z", "seconds")
        assert got == {"iso": "2026-11-08T19:41:07Z", "utc": "2026-11-08 19:41:07 UTC",
                       "words": "12:41:07 MST"}

    @pytest.mark.parametrize("mode, words", [
        ("", "19:41 UTC"), ("seconds", "19:41:07 UTC"), ("date", "Nov 8 19:41 UTC"),
        ("date-seconds", "Nov 8 19:41:07 UTC"), ("date-year", "Nov 8 2026 19:41 UTC"),
        ("day", "Nov 8 2026")])
    def test_each_mode(self, mode, words):
        from routes.v2 import clock_words
        with zone("UTC"):
            assert clock_words("2026-11-08T19:41:07Z", mode)["words"] == words

    @pytest.mark.parametrize("value", ["2026-11-08T19:41:07Z", "2026-11-08T19:41:07+00:00",
                                       "2026-11-08T19:41:07", "2026-11-08 19:41:07",
                                       1794166867, 1794166867.0])
    def test_every_recorded_shape_is_the_one_instant_in_utc(self, value):
        from routes.v2 import clock_words
        with zone("Asia/Kolkata"):
            got = clock_words(value, "seconds")
        assert got["utc"] == "2026-11-08 19:41:07 UTC" and got["words"] == "01:11:07 IST"
        assert got["iso"].startswith("2026-11-08T19:41:07")

    @pytest.mark.parametrize("value", [None, "", "not a time", False])
    def test_no_instant_is_none(self, value):
        from routes.v2 import clock_words
        assert clock_words(value) is None

    def test_the_macro_draws_it_with_utc_on_its_hover(self):
        from flask import render_template_string
        import app as A
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            got = render_template_string(
                '{% from "v2/_macros.html" import clock %}'
                '{{ clock("2026-11-08T19:41:07Z", "seconds", note="as read") }}|{{ clock("") }}'
                '|{{ clock(none, missing="—") }}|{{ clock("soon") }}')
        assert got == ('<time class="clock" datetime="2026-11-08T19:41:07Z" data-clock="seconds" '
                       'title="2026-11-08 19:41:07 UTC · as read">12:41:07 MST</time>|'
                       '<span class="clock">at an unrecorded time</span>|'
                       '<span class="clock">—</span>|<span class="clock">soon</span>')

    def test_c4540_an_age_s_hover_says_the_instant_as_a_clock_s_does(self):
        """C4540: `stamp`'s hover said the raw ISO instant ("2026-12-14T13:01:00Z") where
        `clock`'s says "2026-12-14 13:01:00 UTC"; one form for both, and a value that is no
        instant is said as recorded."""
        from flask import render_template_string
        import app as A
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            got = render_template_string(
                '{% from "v2/_macros.html" import clock, stamp %}'
                '{{ stamp("2026-12-14T13:01:00Z", "3 min ago", note="read") }}|'
                '{{ clock("2026-12-14T13:01:00Z") }}|{{ stamp("soon", "x") }}')
        age, at, odd = got.split("|")
        hover = re.search(r'title="([^"]*)"', age).group(1)
        assert hover == "2026-12-14 13:01:00 UTC · read", age
        assert hover.split(" · ")[0] == re.search(r'title="([^"]*)"', at).group(1), at
        assert 'datetime="2026-12-14T13:01:00Z"' in age and 'data-age="2026-12-14T13:01:00Z"' \
            in age
        assert 'title="soon"' in odd, odd


class TestMomentsSaidInUtc:
    """Words kept elsewhere too (the AI gateway's usage-limit refusal: its record, the model's
    conversation, an export, an email) say a moment in UTC by name with its date; a screen
    draws them through `times` or `times_text` in the viewer's zone, as it draws an instant
    (C3290's remainder, `routes.v2.UTC_IN_WORDS`)."""

    @pytest.mark.parametrize("said", [
        "until 1 November 2026 00:00 UTC; ask", "until 2026-11-01 00:00 UTC; ask",
        "until 2026-11-01 00:00:00 UTC; ask", "until 2026-11-01T00:00:00Z; ask",
        # C3415: an SDN loop line kept before C3290 named its ISO instant UTC as well; the
        # word goes with the instant, never left after a local time.
        "until 2026-11-01T00:00:00Z UTC; ask"])
    def test_each_form_is_the_one_instant(self, said, monkeypatch):
        import app as A
        from routes.v2 import times, times_text
        # Its own now (C4591): a day later, so the moment is "date", never the real day's.
        monkeypatch.setattr("routes.v2._now", lambda tz: _at("2026-11-02T12:00:00Z", tz))
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            drawn, text = str(times(said)), times_text(said)
        assert ('<time class="clock" datetime="2026-11-01T00:00:00Z" data-clock="date" '
                'title="2026-11-01 00:00:00 UTC">Oct 31 18:00') in drawn, drawn
        assert drawn.startswith("until <time") and drawn.endswith("</time>; ask"), drawn
        assert text == "until Oct 31 18:00 MDT; ask", text

    @pytest.mark.parametrize("now, mode, words", [
        ("2026-11-02T12:00:00Z", "date", "Oct 31 18:00 MDT"),
        ("2027-05-01T12:00:00Z", "date-year", "Oct 31 2026 18:00 MDT"),
        ("2026-04-01T12:00:00Z", "date-year", "Oct 31 2026 18:00 MDT")])
    def test_c4591_a_moment_half_a_year_off_names_its_year(self, monkeypatch, now, mode,
                                                            words):
        """C4591: a clock stuck in 2019 read "Sep 23 at Sep 21", the year only on hover. A
        moment about half a year or more from now (either way) is drawn with its year."""
        import app as A
        from routes.v2 import times, times_text
        monkeypatch.setattr("routes.v2._now", lambda tz: _at(now, tz))
        said = "until 2026-11-01T00:00:00Z; ask"
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            drawn, text = str(times(said)), times_text(said)
        assert f'data-clock="{mode}"' in drawn, drawn
        assert text == f"until {words}; ask", text

    @pytest.mark.parametrize("said", [
        "since 14:02 UTC", "the day 2026-11-01 in UTC", "1 Novembers 2026 00:00 UTC",
        "v2026-11-01 00:00 UTC", "32 November 2026 00:00 UTC is no day"])
    def test_a_time_without_its_whole_date_is_left(self, said):
        import app as A
        from routes.v2 import times, times_text
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            assert str(times(said)) == said and times_text(said) == said

    def test_c4672_words_with_no_instant_never_ask_the_viewer_s_zone(self, monkeypatch):
        """C4672: Devices draws every row's status words through `times_text`, nearly all with
        no instant in them, and each asked the viewer's zone (17 of the page's 900.6 Python
        calls a device). The zone is asked where an instant is drawn, never for words that
        hold none."""
        import app as A
        from routes.v2 import times_text
        asked = []

        def counted():
            asked.append(1)
            return None
        monkeypatch.setattr("routes.v2.viewer_zone", counted)
        monkeypatch.setattr("routes.v2._now", lambda tz: _at("2026-11-02T12:00:00Z", tz))
        with zone("America/Denver"), A.app.test_request_context("/v2/"):
            assert times_text("Reachable") == "Reachable"
            assert times_text("") == ""
            assert asked == []
            got = times_text("from 2026-11-01T00:00:00Z until 2026-11-01T02:00:00Z")
        assert asked, "words with an instant are drawn in the viewer's zone"
        assert got.startswith("from Oct 31 ") and " until Oct 31 " in got, got


# ── The viewer's kept zone (modules/time_zones.py, routes/settings_v2.time_zone) ─────────────

from tests.conftest import TEST_PERSON  # noqa: E402
from tests.test_settings_v2 import networks  # noqa: E402,F401 (the fixture: a temporary store)

CARD = "/v2/settings/installation/time-zone"
JUL, NOV = "2026-07-08T19:41:07Z", "2026-11-08T19:41:07Z"


def TZ():
    from modules import time_zones
    return time_zones


@pytest.fixture
def kept(networks):  # noqa: F811
    """The test's own data folder, and the file the store keeps."""
    return {"client": networks["client"], "path": networks["dir"] / "time_zones.json"}


@contextmanager
def kept_zone(zone_name, person=TEST_PERSON):
    """*person* reads every screen in *zone_name* while the block runs (their kept zone, set
    as their Change… sets it); the store this made is removed after."""
    path = TZ()._path()
    was = open(path, "rb").read() if os.path.exists(path) else None
    try:
        _keep(zone_name, person=person)
        yield
    finally:
        if was is None:
            if os.path.exists(path):
                os.remove(path)
        else:
            with open(path, "wb") as fh:
                fh.write(was)


@contextmanager
def first_visit(person=TEST_PERSON, bound_s=10.0):
    """After a browser test has opened a page as *person*'s first visit: wait (by the store,
    at most *bound_s*: the send measured under 1 s, 2026-11-12) until the page has kept the
    browser's zone, and yield it; the test opens its page again, drawn by the server in that
    zone. The store the visit made is removed after, so no later test of this process reads
    it. (The test names each page it opens itself, so tests/presence_only.py reads them.)"""
    path = TZ()._path()
    try:
        end = time.time() + bound_s
        while not TZ().stored(person):
            assert time.time() < end, f"no zone was kept within {bound_s} s of the first visit"
            time.sleep(0.1)
        yield TZ().stored(person)
    finally:
        if os.path.exists(path):
            os.remove(path)


def _keep(zone_name, source="person", person=TEST_PERSON):
    return TZ().set_zone(person, zone_name, by=person, actor_verified="access", source=source)


def _draw(src, headers=None):
    from flask import render_template_string
    import app as A
    with A.app.test_request_context("/v2/", headers=headers or {}):
        return render_template_string('{% from "v2/_macros.html" import clock %}' + src)


def _words(html):
    return re.findall(r"<time [^>]*>([^<]*)</time>", html)


def _fragment(src, said):
    """*src* drawn as a fragment whose page said it named *said* (C3292), and the zone its
    answer says it named (routes/v2._zone_named_answer), None when it named none."""
    from flask import Response, render_template_string
    import app as A
    from routes.v2 import _zone_named_answer
    with A.app.test_request_context("/v2/", headers={"HX-Request": "true",
                                                     "X-NMAS-Zone-Named": said}):
        html = render_template_string('{% from "v2/_macros.html" import clock %}' + src)
        return html, _zone_named_answer(Response()).headers.get("X-NMAS-Zone-Named")


def _shell(src):
    """*src* drawn as a page's main, in the v2 shell (templates/v2/base.html)."""
    from flask import render_template_string
    import app as A
    from routes.v2 import _who
    with A.app.test_request_context("/v2/"):
        return render_template_string('{% extends "v2/base.html" %}'
                                      '{% from "v2/_macros.html" import clock %}'
                                      '{% block main %}' + src + '{% endblock %}', who=_who())


class TestTheViewersZone:
    """Every time a page draws is in the viewer's kept zone, the zone named once per response."""

    def test_a_kept_zone_draws_the_page_in_it_naming_it_once(self, kept):
        _keep("Asia/Kolkata")
        with zone("America/Denver"):
            got = _draw('{{ clock("%s", "seconds") }} {{ clock("%s") }}' % (NOV, NOV))
        assert _words(got) == ["01:11:07 IST", "01:11"], got
        assert got.count('title="2026-11-08 19:41:07 UTC"') == 2
        assert got.count(f'datetime="{NOV}"') == 2

    def test_a_time_across_a_daylight_saving_change_names_its_own_zone(self, kept):
        _keep("America/Denver")
        got = _draw('{{ clock("%s") }} {{ clock("%s") }} {{ clock("%s") }}' % (NOV, JUL, NOV))
        assert _words(got) == ["12:41 MST", "13:41 MDT", "12:41"], got

    def test_a_fragment_names_only_a_zone_unlike_its_page_s(self, kept):
        _keep("UTC")
        got = _draw('{{ clock("%s") }} {{ clock("%s", "day") }}' % (NOV, NOV),
                    headers={"HX-Request": "true"})
        assert _words(got) == ["19:41", "Nov 8 2026"], got

    def test_a_picker_s_choice_names_its_zone_and_leaves_the_page_s_naming(self, kept):
        _keep("UTC")
        got = _draw('{% from "v2/_macros.html" import clock_option %}'
                    '{{ clock_option("run-1", "run-1 · started {at}", "' + NOV + '") }}'
                    '{{ clock("' + NOV + '") }}')
        assert ">run-1 · started Nov 8 19:41:07 UTC</option>" in got, got
        assert _words(got) == ["19:41 UTC"], got

    def test_c3292_a_fragment_whose_page_named_no_zone_names_it_and_answers_which(self, kept):
        """C3292: a page whose times all arrive in fragments named the zone nowhere. Its
        script says so (`X-NMAS-Zone-Named: none`): the fragment names the zone beside its
        first time and answers with it, for the script to mark the region it swaps."""
        _keep("UTC")
        html, said = _fragment('{{ clock("%s") }} {{ clock("%s") }}' % (NOV, NOV), "none")
        assert _words(html) == ["19:41 UTC", "19:41"], html
        assert said == "UTC", said

    def test_c3292_a_fragment_names_only_a_zone_unlike_the_one_its_page_named(self, kept):
        _keep("UTC")
        same, same_said = _fragment('{{ clock("%s") }}' % NOV, "UTC")
        other, other_said = _fragment('{{ clock("%s") }}' % NOV, "MST")
        assert _words(same) == ["19:41"] and same_said is None, (same, same_said)
        assert _words(other) == ["19:41 UTC"] and other_said == "UTC", (other, other_said)

    def test_c3292_a_page_that_named_its_zone_says_so_after_its_last_time(self, kept):
        """The shell's marker (templates/v2/base.html), drawn after every time the page
        draws; a page that named none draws none. No `<time>` changes for it."""
        _keep("UTC")
        named = _shell('<p>{{ clock("%s") }}</p>' % NOV)
        plain = _shell("<p>no time here</p>")
        assert re.search(r'<time class="clock" datetime="' + NOV + r'" data-clock title='
                         r'"2026-11-08 19:41:07 UTC">19:41 UTC</time>', named), named
        assert named.index("19:41 UTC</time>") < named.index('<span hidden data-zone-named="UTC">')
        assert "data-zone-named" not in plain

    def test_c3292_the_script_says_the_zone_named_marks_a_region_and_redraws_a_choice(
            self, kept, monkeypatch):
        """In a real browser (America/Denver), each press an htmx event dispatched, its
        effect read by the next script: a fragment answering `X-NMAS-Zone-Named` marks the
        region it swapped; a request says that zone, 'none' when the only mark is inside its
        target (the answer replaces it) or gone (a later answer named none); and the first
        visit's redraw (`redrawTimes`) draws a time and a picker's choice in the browser's
        zone, moving the mark to it."""
        from tests import browser
        if not browser.available()[0]:
            pytest.skip(browser.available()[1])
        import app as A

        monkeypatch.setenv("TZ", "America/Denver")
        setup = ("document.querySelectorAll('[data-zone-named]').forEach(function (m) {"
                 " m.removeAttribute('data-zone-named'); });"
                 "var box = document.createElement('div'); box.id = 'c3292';"
                 "box.innerHTML = '<div id=\"c3292-in\"><time datetime=\"" + NOV + "\""
                 " data-clock>19:41 UTC</time></div><select><option value=\"run-1\""
                 " title=\"2026-11-08 19:41:07 UTC\">run-1 · started Nov 8 19:41:07 UTC"
                 "</option></select>';"
                 "document.body.appendChild(box); window.__c3292 = {}; return 1;")
        swap = ("var swapped = function (z) { document.body.dispatchEvent(new CustomEvent("
                "'htmx:afterSwap', {bubbles: true, detail: {target: document.getElementById("
                "'c3292-in'), xhr: {getResponseHeader: function (n) {"
                " return n === 'X-NMAS-Zone-Named' ? z : null; }}}})); };")
        ask = ("var asked = function (name, target) {"
               " var d = {headers: {}, target: target, elt: target || document.body,"
               " verb: 'get', path: '/v2/c3292', parameters: {}};"
               " document.body.dispatchEvent(new CustomEvent('htmx:configRequest',"
               " {bubbles: true, detail: d})); window.__c3292[name] = d; };")
        read = ("var out = {}; for (var k in window.__c3292)"
                " out[k] = window.__c3292[k].headers['X-NMAS-Zone-Named'];"
                "out.mark = document.getElementById('c3292-in').getAttribute('data-zone-named');"
                "out.time = document.querySelector('#c3292 time').textContent;"
                "out.option = document.querySelector('#c3292 option').textContent; return out;")
        with browser.Served(A.app) as srv, browser.Browser() as b:
            try:
                b.go(srv.url("/v2/settings/installation"))
                b.wait_for("return !!(window.NMAS_V2 && window.NMAS_V2.zoneMarked)", 10)
                # C4747: the first visit's own redraw (`firstVisitZone`, on the zone's save
                # answering) sets `data-tz-kept` just before it redraws; set up only after it,
                # or it redraws this test's box first (CI #3141: the mark already MST).
                b.wait_for("return document.body.getAttribute('data-tz-kept')", 10)
                b.js(setup)
                b.js(swap + "swapped('UTC'); return 1;")
                b.js(ask + "asked('page', document.querySelector('header'));"
                     "asked('inside', document.getElementById('c3292-in')); return 1;")
                marked = b.js(read)
                b.js("window.NMAS_V2.redrawTimes(); return 1;")
                drawn = b.js(read)
                b.js(swap + ask + "swapped(null); asked('gone', document.querySelector('header'));"
                     " return 1;")
                gone = b.js(read)
            finally:
                b.go("about:blank")
        assert marked["mark"] == "UTC", marked
        assert marked["page"] == "UTC" and marked["inside"] == "none", marked
        assert drawn["time"] == "12:41 MST" and drawn["mark"] == "MST", drawn
        assert drawn["option"] == "run-1 · started Nov 8 12:41:07 MST", drawn
        assert gone["mark"] is None and gone["gone"] == "none", gone

    @pytest.mark.real_identity
    def test_a_viewer_with_no_identity_reads_the_host_s_zone_named(self, kept):
        _keep("Asia/Kolkata")
        with zone("America/Denver"):
            got = _draw('{{ clock("%s") }}' % NOV)
        assert _words(got) == ["12:41 MST"], got

    def test_an_unreadable_store_draws_the_host_s_zone(self, kept):
        kept["path"].write_text("not json", encoding="utf-8")
        with zone("America/Denver"):
            got = _draw('{{ clock("%s") }}' % NOV)
        assert _words(got) == ["12:41 MST"], got


class TestTheStore:
    def test_a_zone_is_kept_with_who_set_it_and_where_from_owner_only(self, kept):
        out = _keep("Europe/London")
        assert (out["zone"], out["was"], out["nothing"]) == ("Europe/London", "", False)
        table = json.loads(kept["path"].read_text())
        assert set(table[TEST_PERSON]) == {"zone", "set_by", "actor_verified", "at", "source"}
        assert (table[TEST_PERSON]["source"], table[TEST_PERSON]["set_by"]) == ("person",
                                                                               TEST_PERSON)
        assert stat.S_IMODE(os.stat(kept["path"]).st_mode) == 0o600

    @pytest.mark.parametrize("bad", ["Mars/Olympus", "Mountain Time", "../etc/passwd",
                                     "/etc/localtime", "", "  "])
    def test_a_zone_zoneinfo_does_not_know_is_refused_naming_it(self, kept, bad):
        with pytest.raises(TZ().Refused) as said:
            _keep(bad)
        assert (f"'{bad}'" in str(said.value)) if bad.strip() else "none was given" in str(
            said.value)
        assert not kept["path"].exists()

    def test_the_browser_s_zone_never_replaces_one_kept(self, kept):
        _keep("Europe/London")
        out = _keep("America/Denver", source="browser")
        assert out["nothing"] and TZ().stored(TEST_PERSON) == "Europe/London"

    def test_the_browser_s_zone_is_kept_on_a_first_visit(self, kept):
        out = _keep("America/Denver", source="browser")
        assert not out["nothing"] and TZ().stored(TEST_PERSON) == "America/Denver"
        assert json.loads(kept["path"].read_text())[TEST_PERSON]["source"] == "browser"

    def test_another_person_s_zone_is_refused(self, kept):
        with pytest.raises(TZ().Refused) as said:
            TZ().set_zone("sam@example.invalid", "UTC", by=TEST_PERSON, actor_verified="access")
        assert "one person's own" in str(said.value)

    def test_an_unreadable_store_refuses_the_write_and_keeps_its_bytes(self, kept):
        kept["path"].write_text("not json", encoding="utf-8")
        with pytest.raises(TZ().Unreadable):
            _keep("UTC")
        assert kept["path"].read_text() == "not json"


class TestTheRoute:
    def test_change_saves_the_viewer_s_own_and_says_so(self, kept):
        r = kept["client"].post(CARD + "/save", data={"zone": "Asia/Kolkata"},
                                headers={"HX-Request": "true"})
        body = r.get_data(as_text=True)
        assert r.status_code == 200 and "now drawn in <strong>Asia/Kolkata</strong>" in body
        assert TZ().stored(TEST_PERSON) == "Asia/Kolkata"

    def test_an_unknown_zone_is_refused_in_place_naming_it(self, kept):
        r = kept["client"].post(CARD + "/save", data={"zone": "Mars/Olympus"},
                                headers={"HX-Request": "true"})
        body = r.get_data(as_text=True)
        assert r.status_code == 409 and "&#39;Mars/Olympus&#39; is not one" in body, body
        assert 'value="Mars/Olympus"' in body and not kept["path"].exists()

    def test_the_first_visit_s_send_keeps_the_browser_s_and_then_nothing_more(self, kept):
        page = kept["client"].get("/v2/").get_data(as_text=True)
        assert f'data-tz-first="{CARD}/save"' in page, "a first visit asks for the browser's zone"
        r = kept["client"].post(CARD + "/save", data={"zone": "America/Denver",
                                                      "source": "browser"})
        assert r.status_code == 200 and TZ().stored(TEST_PERSON) == "America/Denver"
        again = kept["client"].get("/v2/").get_data(as_text=True)
        assert "data-tz-first" not in again, "once kept, no page asks again"

    def test_c4539_a_page_carries_the_kept_zone_for_its_charts_and_none_while_unkept(self, kept):
        """C4539: the charts draw in the zone the page carries (`data-tz-kept`), the viewer's
        kept zone as the server draws every time in; none while nothing is kept, where they
        draw in the browser's own (and the first visit's send keeps it)."""
        page = kept["client"].get("/v2/").get_data(as_text=True)
        assert not TZ().stored(TEST_PERSON) and "data-tz-kept" not in page, "none is kept yet"
        _keep("Asia/Kathmandu")
        page = kept["client"].get("/v2/").get_data(as_text=True)
        # The zone the page carries is the store's, as the server's own times read it.
        assert re.findall(r'data-tz-kept="([^"]*)"', page) == [TZ().stored(TEST_PERSON)], \
            page[:400]

    def test_the_card_says_where_the_zone_came_from(self, kept):
        assert "none is kept for you yet" in kept["client"].get(CARD).get_data(as_text=True)
        kept["client"].post(CARD + "/save", data={"zone": "America/Denver", "source": "browser"})
        body = kept["client"].get(CARD).get_data(as_text=True)
        assert "<strong>America/Denver</strong>" in body and "from your browser" in body
        r = kept["client"].post(CARD + "/save", data={"zone": "Europe/London"},
                                headers={"HX-Request": "true"})
        assert "in place of America/Denver" in r.get_data(as_text=True)
        body = kept["client"].get(CARD).get_data(as_text=True)
        assert "<strong>Europe/London</strong>" in body and "chosen by you" in body
