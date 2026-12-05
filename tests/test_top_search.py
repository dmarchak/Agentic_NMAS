"""The top bar's one search (C4462; board top-search; the UX proposal: "one search (devices,
pages and commands, opened with /)"), on tests/test_device_v2's `lab` (the real app; r3 and r9
in the network's inventory):

- the matching: a name starting with the text before one containing it; a command by its words
  or the words it is known by; a page by its sidebar label; "show " offered to Run commands;
  each group capped; nothing typed answers nothing;
- the answers fragment: the three groups as links, the first marked, `data-q` the text they
  answer; an unreadable inventory said, never drawn as no device; nothing found said;
- typed in a real browser: the answers open, ↓ moves the mark, Enter opens the marked answer;
  with nothing found Enter opens a device by the name typed, as the box always did.
"""

import html as _h
import re

import pytest

from modules import search as S
from tests.test_device_capture_v2 import live_browser  # noqa: F401  (the fixture)
from tests.test_device_v2 import lab  # noqa: F401  (the fixture)

FLEET = [{"name": n, "platform": p} for n, p in
         (("core-r30", "cisco_ios"), ("r3", "cisco_iosxe"), ("r31", "cisco_ios"),
          ("s1", "cisco_ios"))]


class TestTheMatching:
    def test_a_name_starting_with_the_text_comes_first(self):
        got = S.find("Lab", "r3", FLEET)
        assert [d["words"] for d in got["devices"]] == ["r3", "r31", "core-r30"], got
        assert got["devices"][0]["args"] == {"name": "r3"} and got["any"]

    def test_a_command_by_its_words_or_what_it_is_known_by(self):
        assert [c["words"] for c in S.find("Lab", "write memory", FLEET)["commands"]] == [
            "Save all configs…"]
        assert "Export activity…" in [c["words"] for c in S.find("Lab", "csv", [])["commands"]]

    def test_a_page_by_its_sidebar_label_and_its_destination(self):
        got = {p["words"]: p["where"] for p in S.find("Lab", "templ", [])["pages"]}
        assert got == {"Templates": "Configuration"}, got

    def test_a_read_command_is_offered_to_run_commands_filled_in(self):
        first = S.find("Lab", "show  ip route", FLEET)["commands"][0]
        assert first["words"] == "Run show ip route on devices…"
        assert (first["endpoint"], first["args"]) == ("reads_v2.show_commands",
                                                      {"command": "show ip route"})

    def test_each_group_is_capped_and_nothing_typed_answers_nothing(self):
        many = [{"name": f"r{i}", "platform": ""} for i in range(40)]
        assert len(S.find("Lab", "r", many)["devices"]) == S.LIMITS["devices"]
        empty = S.find("Lab", "   ", many)
        assert not empty["any"] and empty["q"] == "" and not empty["devices"]


def _drop(lab, typed):  # noqa: F811
    r = lab["client"].get("/v2/search", query_string={"name": typed, "list": "Lab"})
    return r, _h.unescape(r.get_data(as_text=True))


class TestTheAnswers:
    def test_three_groups_as_links_the_first_marked(self, lab):  # noqa: F811
        r, html = _drop(lab, "r")
        assert r.status_code == 200 and 'data-q="r"' in html and " hidden" not in html[:200]
        links = re.findall(r'<a class="search-res( on)?" role="option" aria-selected="(\w+)" '
                           r'href="([^"]+)"><span class="search-words[^"]*">([^<]+)</span>', html)
        assert links and links[0][0] == " on" and links[0][1] == "true", links
        assert all(not on for on, *_ in links[1:])
        assert ("/v2/device/r3" in links[0][2]) and links[0][3] == "r3", links[0]
        # Every answer opens: each link answers.
        for _on, _sel, href, words in links:
            assert lab["client"].get(href).status_code == 200, (words, href)
        # The devices offered are the inventory's, and no other.
        from modules import reads_page
        held = {d["name"] for d in reads_page.inventory("Lab")}
        assert held >= {"r3", "r9"}
        assert {w for _o, _s, h, w in links if "/v2/device/" in h} <= held

    def test_an_unreadable_inventory_is_said_never_no_device(self, lab, monkeypatch):  # noqa: F811
        asked = []

        def broken(name):
            asked.append(name)
            raise OSError("the inventory file is unreadable")
        monkeypatch.setattr("modules.reads_page.inventory", broken)
        _r, html = _drop(lab, "r3")
        assert asked == ["Lab"], asked
        assert "Lab's devices could not be read (the inventory file is unreadable)" in html
        # The commands and pages still answer.
        _r, save = _drop(lab, "save")
        assert "Save all configs…" in save and "could not be read" in save

    def test_nothing_found_is_said(self, lab):  # noqa: F811
        _r, html = _drop(lab, "zz9")
        assert 'Nothing in Lab matches "zz9"' in html and 'class="search-res' not in html
        from modules import reads_page
        assert "zz9" not in {d["name"] for d in reads_page.inventory("Lab")}
        _r, none = _drop(lab, "")
        assert re.search(r'id="search-results" data-q="" hidden', none), none


# ------------------------------------------------ typed in a real browser, where Firefox runs

SETTLED = "document.readyState === 'complete' && !!window.NMAS"


@pytest.fixture
def served(lab, live_browser):  # noqa: F811
    browser, srv, b = live_browser
    yield {"b": b, "srv": srv}
    try:
        b.go("about:blank")
    finally:
        browser.close_socketio_sessions()


def _type(b, text):
    b.js("var i = document.querySelector('form.jump input[name=name]'); i.focus();"
         f" i.value = {text!r}; i.dispatchEvent(new Event('input', {{bubbles: true}}));")


class TestTypedInARealBrowser:
    def test_the_answers_open_the_mark_moves_and_enter_opens_it(self, served):
        b, srv = served["b"], served["srv"]
        b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && !d.hidden && d.getAttribute('data-q') === 'r'"
                   " && d.querySelectorAll('.search-res').length > 1", 10)
        b.js("document.querySelector('form.jump input[name=name]').dispatchEvent("
             "new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true}))")
        second = b.js("var l = document.querySelectorAll('#search-results .search-res');"
                      " return l[1].classList.contains('on') && !l[0].classList.contains('on')"
                      " ? l[1].getAttribute('href') : ''")
        assert second, "ArrowDown did not move the mark to the second answer"
        b.js("document.querySelector('form.jump').requestSubmit()")
        b.wait_for(f"return location.pathname + location.search === {second!r} || "
                   f"location.href.endsWith({second!r})", 10)

    def test_with_nothing_found_enter_opens_a_device_by_name(self, served):
        b, srv = served["b"], served["srv"]
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r9")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && d.getAttribute('data-q') === 'r9'", 10)
        _type(b, "zz9")
        b.wait_for("var d = document.getElementById('search-results');"
                   " return d && d.getAttribute('data-q') === 'zz9'"
                   " && !d.querySelector('.search-res')", 10)
        b.js("document.querySelector('form.jump').requestSubmit()")
        b.wait_for("return location.pathname === '/v2/device/zz9'", 10)
        # Esc closes the answers.
        b.go(srv.url("/v2/"))
        b.wait_for(f"return {SETTLED}", 15)
        _type(b, "r")
        b.wait_for("return !document.getElementById('search-results').hidden", 10)
        b.js("document.querySelector('form.jump input[name=name]').dispatchEvent("
             "new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}))")
        assert b.js("return document.getElementById('search-results').hidden") is True
