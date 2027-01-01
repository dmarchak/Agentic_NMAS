"""The manual (NSOT_GUI_BRIEF 10 and 10a; the operator, 2026-10-02: "a v2 screen
isn't done until its manual section and info link exist").

Every check reads the population from the program itself, with floors:
- every SIDEBAR destination (read from the rendered v2 frame) has a Screens page;
- every DEVICE-PAGE tab (``routes.device_v2.TABS``) has its section;
- every OPERATION has a How it works page, and every step its code DECLARES
  (``modules.manual.OPERATIONS``) is named on that page, read from the code;
  an operation declaring none is listed with why, and that list only shrinks;
- every INFO LINK in a v2 template names a page and section that exist;
- every v2 PAGE template carries an info link (one exemption, named);
- every page renders, every diagram is used, and the renderer cannot carry
  markup (all text escaped, unknown link forms refused).
The suite runs in CI, so a new screen or operation without its manual fails it.
"""

import os
import re

import markupsafe

import pytest

from modules import manual
from modules import manual_diagrams as D
from tests import manual_actions as A

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V2 = os.path.join(ROOT, "templates", "v2")
INFO_CALL = re.compile(r"info\(\s*'([a-z0-9-]+)'(?:\s*,\s*'([a-z0-9-]*)')?")
#: A v2 page that carries no info link, and why.
NO_INFO = {"not_found.html": "an error page: what it says is the whole of what there is to know"}
#: Operations whose code declares no step list yet (brief 10a's stepper work
#: adds one to each). Only shrinks.
UNDECLARED_CEILING = 2  # 3 until persist's STEPS were declared (K33); 4 until retire declared its steps (C1332 to C1342); 5 until rotate (C370)


def _client():
    import app as A
    return A.app.test_client()


def _templates():
    return {f: open(os.path.join(V2, f), encoding="utf-8").read()
            for f in sorted(os.listdir(V2)) if f.endswith(".html")}


def _info_calls(text):
    return [(m.group(1), m.group(2) or "") for m in INFO_CALL.finditer(text)
            if not text[max(0, m.start() - 8):m.start()].endswith("macro ")]


def unresolved(calls):
    """The info calls naming a page or section the manual lacks. A section is checked by
    what the side panel resolves (``manual.section``), not by the page's anchors: five links
    named a `###` anchor the page drew and the panel answered 404 (K33, 2026-10-19)."""
    bad = []
    for slug, sec in calls:
        try:
            manual.load(slug)
        except manual.ManualError:
            bad.append((slug, sec, "no such page"))
            continue
        try:
            manual.section(slug, sec)
        except manual.ManualError:
            bad.append((slug, sec, "no such section"))
    return bad


class TestEveryPageRenders:
    def test_floor_and_each_renders(self):
        assert len(manual.PAGES) >= 25
        for slug, _t, _g, _f in manual.PAGES:
            doc = manual.load(slug)
            assert doc["title"] and doc["html"], slug

    def test_every_diagram_is_used_and_carries_no_style_or_script(self):
        ddir = os.path.join(manual.MANUAL_DIR, "diagrams")
        names = sorted(f[:-4] for f in os.listdir(ddir) if f.endswith(".svg"))
        assert len(names) >= 4
        used = "".join(manual.source(s) for s, _t, _g, _f in manual.PAGES)
        for n in names:
            assert f"diagrams/{n}.svg" in used, f"{n}.svg is used by no page"
            assert manual.diagram(n).startswith("<svg")

    def test_the_concepts_are_drawn(self):
        """The operator: diagrams where the concept is visual (drift, Mode B, rotation and
        persist, how a baseline is earned; the model itself)."""
        for page, name in (("onboard", "onboard"), ("getting-started", "intent-golden-device"),
                           ("drift", "drift"), ("baselines", "baselines"),
                           ("merge-and-mode-b", "merge-and-mode-b"),
                           ("credentials-lifecycle", "credentials-lifecycle")):
            assert f"diagrams/{name}.svg" in manual.source(page), (page, name)


class TestTheRendererCarriesNoMarkup:
    def test_text_is_escaped(self):
        out = manual.render("# T\n\nA <script>x</script> and **<b>bold</b>** and `<i>`\n")
        assert "<script>" not in out["html"] and "&lt;script&gt;" in out["html"]
        assert "<b>" not in out["html"] and "<i>" not in out["html"]

    @pytest.mark.parametrize("link", ["[x](https://example.com)", "[x](javascript:alert(1))",
                                      "[x](no-such-page)", "[x](../etc)"])
    def test_an_unknown_link_form_is_refused(self, link):
        with pytest.raises(manual.ManualError):
            manual.render(f"# T\n\n{link}\n")

    def test_the_link_forms_it_takes(self):
        out = manual.render("# T\n\n[a](deploy) [b](deploy#the-run-stage-by-stage) [c](#x) "
                            "[d](/v2/devices)\n")
        for href in ('href="/v2/help/deploy"', 'href="/v2/help/deploy#the-run-stage-by-stage"',
                     'href="#x"', 'href="/v2/devices"'):
            assert href in out["html"]

    def test_a_diagram_with_inline_style_or_script_is_refused(self, tmp_path, monkeypatch):
        (tmp_path / "diagrams").mkdir()
        (tmp_path / "diagrams" / "bad.svg").write_text('<svg><rect style="fill:red"></rect></svg>')
        monkeypatch.setattr(manual, "MANUAL_DIR", str(tmp_path))
        with pytest.raises(manual.ManualError):
            manual.diagram("bad")

    def test_lists_and_sections(self):
        out = manual.render("# T\n\n## One\n\n- a\n  more\n- b\n  1. c\n\n## Two\n\ntext\n")
        assert "<ul><li>a more</li><li>b<ol><li>c</li></ol></li></ul>" in out["html"]
        assert out["anchors"] == ["one", "two"]
        assert "text" not in out["sections"]["one"] and "text" in out["sections"]["two"]


class TestEverySidebarDestinationHasItsPage:
    def _sidebar(self):
        # Premise corrected (C4452, docs/UX_FORK.md): a destination's pages are drawn beneath it
        # only on its own pages, so the sidebar is read on each destination's page.
        labels = []
        for path in ("/v2/help/getting-started", "/v2/devices", "/v2/incidents",
                     "/v2/monitoring", "/v2/intent", "/v2/dhcp", "/v2/settings"):
            html = _client().get(path).get_data(as_text=True)
            nav = html.split('aria-label="Main"', 1)[1].split("</nav>", 1)[0]
            labels += [x for x in re.findall(
                r'class="nav-item[^"]*"[^>]*>.*?<span[^>]*>([^<]+)</span>', nav)
                if x not in labels]
        return labels

    def test_floor(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        labels = self._sidebar()
        assert len(labels) >= 11, labels
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_each_has_a_screens_page(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        for label in self._sidebar():
            assert label in manual.SCREENS, f"the sidebar's {label!r} has no manual page"
            assert manual.page(manual.SCREENS[label])["group"] == "Screens"
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_a_destination_without_a_page_is_found(self):
        """The control: a sidebar label the manual does not declare."""
        assert "Fleet map" not in manual.SCREENS

    def test_every_device_tab_has_its_section(self):
        from routes.device_v2 import TABS
        anchors = manual.load("device-page")["anchors"]
        assert len(TABS) >= 8
        for key, _label in TABS:
            assert key in manual.DEVICE_TABS, f"device tab {key!r} has no manual section"
            assert manual.DEVICE_TABS[key] in anchors, key


class TestEveryOperationIsExplained:
    REQUIRED = ("deploy", "capture", "restore", "removal", "rotate", "persist", "seed",
                "onboard", "adopt", "retire", "monitoring-templates", "update")

    def test_the_operator_s_list_and_a_floor(self):
        """The operator's twelve (2026-10-02), each with a How it works page."""
        assert len(self.REQUIRED) == 12
        for op in self.REQUIRED:
            assert op in manual.OPERATIONS, op
            assert manual.page(op)["group"] == "How it works", op

    def test_every_declared_step_is_named_on_its_page(self):
        checked = 0
        for op in manual.OPERATIONS:
            steps = manual.declared_steps(op)
            text = manual.source(manual.OPERATION_PAGE.get(op, op))
            for key in steps:
                assert f"`{key}`" in text, f"{op}: the code declares step {key!r}; its page " \
                                           "does not name it"
                checked += 1
        assert checked >= 60, checked

    def test_a_step_missing_from_its_page_is_found(self, monkeypatch):
        """The control: a step the code declares and the page does not name."""
        from modules import pipeline
        monkeypatch.setattr(pipeline, "STAGE_NAMES", list(pipeline.STAGE_NAMES) + ["new_stage"])
        missing = [k for k in manual.declared_steps("deploy")
                   if f"`{k}`" not in manual.source("deploy")]
        assert missing == ["new_stage"]

    def test_undeclared_operations_say_why_and_only_shrink(self):
        undeclared = sorted(op for op, ref in manual.OPERATIONS.items() if ref is None)
        assert undeclared == sorted(manual.UNDECLARED)
        assert len(undeclared) <= UNDECLARED_CEILING
        assert all(len(why) >= 20 for why in manual.UNDECLARED.values())


class TestEveryInfoLinkResolves:
    def test_every_call_in_the_templates(self):
        calls = [c for text in _templates().values() for c in _info_calls(text)]
        assert len(calls) >= 18, len(calls)
        assert unresolved(calls) == []

    def test_a_link_to_a_missing_section_is_found(self):
        assert unresolved([("deploy", "no-such-section"), ("no-such-page", "")]) == [
            ("deploy", "no-such-section", "no such section"),
            ("no-such-page", "", "no such page")]

    def test_a_sub_section_link_is_what_the_panel_resolves(self, monkeypatch):
        """K33: a link to a `###` heading resolves in the panel, drawing that sub-section to
        the next heading of its level or higher; a missing anchor is still found. Planted on a
        page of its own, so it holds whatever the real pages' headings become."""
        text = ("# T\n\n## Top\n\nlead\n\n### Sub one\n\nfirst\n\n### Sub two\n\nsecond\n\n"
                "## Next\n\nafter\n")
        monkeypatch.setattr(manual, "source", lambda slug: text)
        assert unresolved([("deploy", "sub-one"), ("deploy", "top"),
                           ("deploy", "no-such-sub")]) == [
            ("deploy", "no-such-sub", "no such section")]
        one = manual.section("deploy", "sub-one")["html"]
        assert "first" in one and "Sub one" in one
        assert "second" not in one and "after" not in one and "lead" not in one
        top = manual.section("deploy", "top")["html"]
        assert "lead" in top and "first" in top and "second" in top and "after" not in top

    def test_the_panel_answers_each_sub_section_link(self):
        """The five links that answered 404 before K33, each through the panel's route."""
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        c = _client()
        for slug, sec in (("monitoring-templates", "arrival"),
                          ("onboard", "static-a-person-applies-it"),
                          ("publish-remote", "connect"), ("publish-remote", "write-probe"),
                          ("publish-remote", "auto-push")):
            r = c.get(f"/v2/help/{slug}/panel?section={sec}")
            assert r.status_code == 200, (slug, sec)
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_every_v2_page_carries_one(self):
        texts = _templates()
        pages = {f: t for f, t in texts.items() if 'extends "v2/base.html"' in t}
        assert len(pages) >= 12
        for f, text in pages.items():
            if f in NO_INFO:
                continue
            # A page whose header is part of a live region it includes (Topology's, so its
            # counts redraw) carries its link there: one level of include is read.
            whole = text + "".join(texts.get(i, "") for i in
                                   re.findall(r'{%-?\s*include\s+"v2/([^"]+)"', text))
            assert _info_calls(whole), \
                f"{f} has no info link (a v2 screen is not done without one)"
        assert set(NO_INFO) <= set(pages), "an exemption names a page that does not exist"

    def test_every_device_tab_fragment_links_its_section(self):
        texts = _templates()
        for frag, anchor in (("_overview.html", "overview"), ("_intent.html", "intent"),
                             ("_history.html", "history-tab"), ("_monitoring.html", "monitoring-tab"),
                             ("_logs.html", "logs-tab"), ("_netbox.html", "netbox-tab"),
                             ("_neighbours.html", "neighbours")):
            assert ("device-page", anchor) in _info_calls(texts[frag]), frag


class TestTheRoutes:
    def test_every_page_is_served_under_the_strict_policy(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        from modules import csp
        c = _client()
        for slug, title, _g, _f in manual.PAGES:
            r = c.get(f"/v2/help/{slug}")
            assert r.status_code == 200, slug
            assert r.headers.get("Content-Security-Policy") == csp.STRICT_POLICY
            html = r.get_data(as_text=True)
            assert f'aria-current="page"><span>{title}</span>' in html.replace("&#39;", "'"), slug
            assert not re.search(r"<script(?! defer src)|\son[a-z]+=", html.split("<main", 1)[1])
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_every_page_s_title_is_a_summary_its_heading_the_same(self):
        """C3543 (UI_RULES, "a title is a summary of at most 70 characters"): one page's title
        ran to 80 ("… replace a token, turn NetBox writes off"), its h1 on the walk. Each page's
        title (its breadcrumb) and its own "# " heading are at most 70 characters."""
        for slug, title, _g, f in manual.PAGES:
            assert len(title) <= 70, (slug, len(title), title)
            head = manual.source(slug).splitlines()[0]
            assert head.startswith("# ") and len(head) - 2 <= 70, (slug, f, head)

    def test_an_unknown_page_is_404(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        assert _client().get("/v2/help/no-such-page").status_code == 404
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_the_panel_draws_the_section_alone(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        r = _client().get("/v2/help/deploy/panel?section=the-run-stage-by-stage")
        html = r.get_data(as_text=True)
        assert r.status_code == 200 and "ci_gate" in html
        assert "Many devices at once" not in html and "Before the deploy" not in html
        assert 'href="/v2/help/deploy#the-run-stage-by-stage">Open in the manual' in html
        # The brief 10b as signed off: the diagram first, then the steps.
        assert html.index('<figure class="diagram">') < html.index("ci_gate")
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_an_unknown_section_is_404_saying_so(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        r = _client().get("/v2/help/deploy/panel?section=nope")
        assert r.status_code == 404 and "defect to report" in r.get_data(as_text=True)
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_an_info_link_opens_the_panel_and_falls_back_to_the_page(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        html = _client().get("/v2/update").get_data(as_text=True)
        link = re.search(r'<a class="info-link"[^>]*>', html).group(0)
        assert 'href="/v2/help/update"' in link and 'hx-get="/v2/help/update/panel"' in link
        assert 'hx-target="#help-panel-body"' in link and 'x-on:click="openHelp"' in link
        assert 'id="help-panel-body"' in html
        # The panel's request pressed (C2364): it answers with the page's words for the panel.
        r = _client().get("/v2/help/update/panel")
        panel = r.get_data(as_text=True)
        assert r.status_code == 200 and 'href="/v2/help/update">Open in the manual' in panel
        assert "<html" not in panel, "the panel's part, never the whole page"
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_the_sidebar_help_opens_the_manual(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        html = _client().get("/v2/").get_data(as_text=True)
        assert 'href="/v2/help/getting-started"' in html
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'


class TestTheInfoLinkInARealBrowser:
    """The click, in Firefox (where one runs; skipped naming why elsewhere):
    the info link on the Update page opens the side panel with the Update
    page's How it works, without leaving the page, and Escape closes it."""

    def test_the_panel_opens_with_the_section_and_closes(self):
        from tests import browser
        ok, why = browser.available()
        if not ok:
            pytest.skip(f"no real browser here ({why}); the wiring checks above still run")
        import app as A
        with browser.Served(A.app) as srv, browser.Browser() as b:
            try:
                b.go(srv.url("/v2/update"))
                b.wait_for("return !!(window.Alpine && document.querySelector('a.info-link'))")
                assert b.js("var p = document.querySelector('aside.help-panel');"
                            "return p && getComputedStyle(p).display;") == "none"
                b.click("h1 a.info-link")
                b.wait_for("return document.querySelector('#help-panel-body').textContent"
                           ".indexOf('The steps, in order') >= 0")
                assert b.js("return getComputedStyle(document.querySelector("
                            "'aside.help-panel')).display;") != "none"
                assert b.js("return location.pathname;") == "/v2/update"
                b.js("document.body.dispatchEvent(new KeyboardEvent('keydown', "
                     "{key: 'Escape', bubbles: true}));")
                b.wait_for("return getComputedStyle(document.querySelector("
                           "'aside.help-panel')).display === 'none'")
            finally:
                b.go("about:blank")
                browser.close_socketio_sessions()


# ---------------------------------------------------------------- brief 10b, signed off

class TestEveryDiagramIsDrawnFromTheKey:
    """Every diagram is GENERATED by modules/manual_diagrams.py from the shared key: the
    committed file equals what the module draws (a hand edit is caught), every file is drawn
    by the module and every drawn one committed, every class is the key's, and each carries
    its description in words."""

    def _files(self):
        ddir = os.path.join(manual.MANUAL_DIR, "diagrams")
        return {f[:-4]: open(os.path.join(ddir, f), encoding="utf-8").read()
                for f in os.listdir(ddir) if f.endswith(".svg")}

    def test_every_file_is_what_the_module_draws(self):
        files = self._files()
        assert len(D.DIAGRAMS) >= 20
        assert set(files) == set(D.DIAGRAMS), "run scripts/nmas-manual-diagrams"
        for name in D.DIAGRAMS:
            assert files[name] == D.draw(name), f"{name}.svg differs: run scripts/nmas-manual-diagrams"

    def test_only_the_key_s_classes(self):
        used = set()
        for name, text in self._files().items():
            classes = set(re.findall(r'class="([^"]+)"', text))
            assert classes <= D.KEY_CLASSES, (name, classes - D.KEY_CLASSES)
            used |= classes
        assert len(used) >= 15, used

    def test_a_class_outside_the_key_is_found(self):
        text = D.svg(10, "w", ['<rect class="dg-pink" x="0" y="0" width="1" height="1"/>'])
        assert set(re.findall(r'class="([^"]+)"', text)) - D.KEY_CLASSES == {"dg-pink"}

    def test_each_says_what_it_shows(self):
        for name in D.DIAGRAMS:
            words = re.search(r'aria-label="([^"]*)"', D.draw(name)).group(1)
            assert len(words) >= 60, name


class TestEveryOperationAndConceptHasADiagram:
    def test_each_how_it_works_and_concept_page_draws_one(self):
        pages = [s for s, _t, g, _f in manual.PAGES if g in ("How it works", "Concepts")]
        assert len(pages) >= 23
        for slug in pages:
            doc = manual.load(slug)
            assert doc["diagrams"], f"{slug} draws no diagram (brief 10b: every page has one)"
            assert doc["lead"], f"{slug}: its diagram must come before its first section"

    def test_a_page_with_no_diagram_is_found(self):
        assert manual.render("# T\n\n## One\n\ntext\n")["diagrams"] == []


class TestEveryActionHasItsLink:
    """Brief 10b: "How does this work?" beside every action button and (i) on every menu row,
    each opening the operation's page. Population: every button-styled control, menu row and
    ellipsis link in a v2 template (tests/manual_actions.py)."""

    def test_the_population_and_a_floor(self):
        texts = _templates()
        ops = [c for t in texts.values() for c in A.controls(t) if c["op"]]
        assert len(ops) >= 20, len(ops)

    def test_c2146_an_alpine_arrow_in_an_attribute_does_not_end_the_tag(self):
        """C2146: an Alpine ``() => x`` holds a ">"; the opening tag is read whole, so the
        control's name is its words, never the rest of the attribute."""
        text = ('<button class="btn" data-op="deploy" x-on:click="() => go()">Deploy…</button>'
                "{{ how('deploy') }}")
        assert [(c["label"], c["op"]) for c in A.controls(text)] == [("Deploy…", "deploy")]

    def test_every_action_is_linked_or_declared(self):
        assert A.problems(_templates()) == []

    def test_every_link_names_a_page_and_section_that_exist(self):
        calls = []
        for text in _templates().values():
            for m in re.finditer(r"how\(\s*'([a-z0-9-]+)'(?:\s*,\s*'([a-z0-9-]*)')?", text):
                calls.append((m.group(1), m.group(2) or ""))
            # A card's list of pages (C4738, "One per card"): each page in it.
            for m in A._HOW_LIST.finditer(text):
                calls += re.findall(r"'([a-z0-9-]+)(?:#([a-z0-9-]+))?'", m.group(1))
        assert len(calls) >= 20
        assert unresolved(calls) == []

    def test_c4738_a_card_s_list_opens_each_page_s_first_sentence(self):
        """One per card (the operator, 2027-01-01; board how-per-card B): the Deploy card's
        link, pressed, opens the panel on each operation the card offers, by its title and
        its page's first sentence, each with Open onto its page; a page the manual lacks is
        said, never dropped."""
        from modules import manual
        text = _templates()["_deploy.html"]
        assert "{{ how(['deploy', 'capture'])" in text
        r = _client().get("/v2/help/panel?pages=deploy,capture")
        body = r.get_data(as_text=True)
        assert r.status_code == 200
        for slug in ("deploy", "capture"):
            assert manual.page(slug)["title"] in body
            assert str(markupsafe.escape(manual.gist(slug))) in body
            assert f'hx-get="/v2/help/{slug}/panel"' in body
        assert manual.gist("deploy").startswith("A deploy moves a device toward its committed")
        missing = _client().get("/v2/help/panel?pages=deploy,no-such-page")
        assert missing.status_code == 404
        assert "no-such-page" in missing.get_data(as_text=True)

    def test_c4738_the_macro_draws_a_list_as_the_list_panel_and_one_page_as_before(self):
        from flask import render_template_string
        from app import app
        with app.test_request_context():
            many = render_template_string(
                "{% from 'v2/_macros.html' import how %}{{ how(['deploy', 'persist']) }}")
            one = render_template_string(
                "{% from 'v2/_macros.html' import how %}{{ how(['deploy']) }}")
            same = render_template_string(
                "{% from 'v2/_macros.html' import how %}{{ how('deploy') }}")
        assert 'hx-get="/v2/help/panel?pages=deploy,persist"' in many
        assert 'data-manual="deploy,persist"' in many and "How does this work?" in many
        assert one == same and 'hx-get="/v2/help/deploy/panel"' in one

    def test_c4738_a_list_entry_keeps_its_section(self):
        """A card's list may name a page's section (`slug#section`), as a one-page link does:
        the panel lists it by the page and the section's heading, the section's first
        sentence, and Open onto that section; a section the page lacks is said."""
        from flask import render_template_string
        from app import app
        from modules import manual
        r = _client().get("/v2/help/panel?pages=getting-started%23ai-spend,ai-background")
        body = r.get_data(as_text=True)
        assert r.status_code == 200, body
        assert 'data-manual="getting-started#ai-spend"' in body
        assert f"{manual.page('getting-started')['title']} › " in body
        assert manual.gist("getting-started", "ai-spend") != manual.gist("getting-started")
        assert str(markupsafe.escape(manual.gist("getting-started", "ai-spend"))) in body
        assert 'hx-get="/v2/help/getting-started/panel?section=ai-spend"' in body
        assert 'href="/v2/help/getting-started#ai-spend"' in body
        assert _client().get("/v2/help/panel?pages=getting-started%23no-such-part").status_code \
            == 404
        with app.test_request_context():
            link = render_template_string("{% from 'v2/_macros.html' import how %}"
                                          "{{ how(['getting-started#ai-spend', 'ai-background']) }}")
        assert 'href="/v2/help/getting-started#ai-spend"' in link
        assert 'data-manual="getting-started#ai-spend,ai-background"' in link

    def test_c4738_a_card_s_states_each_keep_one_link_and_two_drawn_together_are_refused(
            self):
        """One per card counts the links drawn at once: a card whose states are branches of one
        `{% if %}` (a plan, then its result) keeps one link in each, as only one state is ever
        drawn; two links in blocks side by side are drawn together, and refused."""
        states = ('<section class="card">{% if s == "plan" %}<button class="btn" data-op="save">'
                  "Save</button>{{ how('save') }}{% else %}<a class=\"btn\" data-op=\"save\" "
                  "href=\"/x\">Retry</a>{{ how('save') }}{% endif %}</section>")
        side = states.replace("{% else %}", "{% endif %}{% if retry %}")
        assert A.problems({"_probe.html": states}) == []
        refused = A.problems({"_probe.html": side})
        assert any("one per card" in p for p in refused), refused
        # A header drawn two ways (folded, or open) names the card's controls when each way
        # carries the link; without its else, the control below is unnamed when folded is off.
        heads = ('<section class="card">{% if h %}<summary class="card-head"><h2>S</h2>'
                 "{{ how('save') }}</summary>{% else %}<div class=\"card-head\"><h2>S</h2>"
                 "{{ how('save') }}</div>{% endif %}<button class=\"btn\" data-op=\"save\">"
                 "Save</button></section>")
        assert A.problems({"_probe.html": heads}) == []
        one_way = heads.replace("{% else %}", "{% endif %}{% if not h %}")
        assert any("named by no" in p for p in A.problems({"_probe.html": one_way}))

    def test_c4738_a_link_drawn_once_a_row_is_refused(self):
        """One per card means one link for the card, never one beside each row's control: a
        link inside a `{% for %}` opened within its card is refused; the same link after the
        loop, naming what every row offers, is the card's one."""
        rows = ('<section class="card">{% for r in rows %}<button class="btn" data-op="save">'
                "Save</button>{{ how('save') }}{% endfor %}</section>")
        refused = A.problems({"_probe.html": rows})
        assert any("drawn once a row" in p for p in refused), refused
        once = rows.replace("{{ how('save') }}{% endfor %}", "{% endfor %}{{ how('save') }}")
        assert A.problems({"_probe.html": once}) == []
        # A card drawn once per item of a loop outside it keeps its one link.
        cards = ("{% for g in groups %}" + rows.replace("{% for r in rows %}", "")
                 .replace("{% endfor %}", "") + "{% endfor %}")
        assert A.problems({"_probe.html": cards}) == []

    def test_c4738_a_link_read_from_what_its_card_draws_names_what_was_captured(self):
        """The incident card's one link is `how(drawn | data_ops)`, read from what its top
        draws, as Needs attention's strip is: a control inside the captured block, or inside a
        block the includer captured and the block draws (`{{ item_action }}`), is named by it;
        a control outside it is not; and a link beside a control names that control's page."""
        top = ("<section class=\"card\">{% set top %}<button class=\"btn\" data-op=\"save\">Save"
               "</button>{{ item_action }}{% endset %}{{ top }}<button class=\"btn\" "
               "data-op=\"persist\">Keep</button><p class=\"how-head\">{{ how(top | data_ops) }}"
               "</p></section>")
        page = ("{% set item_action %}<a class=\"btn\" data-op=\"restore\" href=\"/r\">Restore"
                "</a>{% endset %}{% include \"v2/_probe.html\" %}")
        got = A.problems({"_probe.html": top, "_page.html": page})
        assert got == ["_probe.html: 'Keep' (data-op=persist) is named by no how() link of its "
                       "card drawn whenever it is"], got
        alone = A.problems({"_page.html": page})
        assert any("'Restore'" in p for p in alone), alone
        beside = "<button class=\"btn\" data-op=\"deploy\">Go</button>{{ how(['restore', 'save']) }}"
        assert "is marked deploy and links" in A.problems({"x.html": beside})[0]

    def test_c4738_two_macros_links_are_drawn_where_each_is_called(self):
        """A macro is drawn where it is called, so two macros' definitions side by side are
        not two links drawn together; a macro's link beside a link of the same macro is."""
        two = ("{%- macro a() -%}<button class=\"btn\" data-op=\"save\">Save</button>"
               "{{ how('save') }}{%- endmacro -%}{%- macro b() -%}<button class=\"btn\" "
               "data-op=\"save\">Busy</button>{{ how('save') }}{%- endmacro -%}"
               "<section class=\"card\">{% if s %}{{ a() }}{% else %}{{ b() }}{% endif %}"
               "</section>")
        assert A.problems({"_probe.html": two}) == []
        one = two.replace("{{ how('save') }}{%- endmacro -%}{%- macro b() -%}", "")
        one = one.replace("Save</button>", "Save</button>{{ how('save') }}", 1)
        assert any("one per card" in p for p in A.problems({"_probe.html": one})), one

    def test_c4738_needs_attention_s_one_link_names_what_its_rows_offer(self):
        """Board how-per-card's C: Needs attention's rows carry no link of their own; the
        filter strip's one "How do these work?" names every operation the drawn rows offer,
        each once, and updates with them (it is drawn from the rows themselves)."""
        from flask import render_template
        from app import app
        rows = [{"id": "x1", "level": "danger", "what": "The emergency access backup is out of date",
                 "source": "breakglass", "action": {"open": "breakglass_export", "list": "Lab",
                                                    "label": "Download the export"}},
                {"id": "x2", "level": "warning", "what": "edge2 holds lines intent lacks",
                 "source": "drift", "action": {"open": "drift", "device": "edge2", "list": "Lab",
                                               "label": "Review the drift"}}]
        with app.test_request_context("/v2/"):
            html = render_template("v2/_attention.html", a={"rows": rows, "sources": [],
                                                             "badge": {"n": 2}},
                                   attention_trigger="nmas:attention from:body")
            one = render_template("v2/_attention.html", a={"rows": rows[:1], "sources": [],
                                                            "badge": {"n": 1}},
                                  attention_trigger="nmas:attention from:body")
        offered = list(dict.fromkeys(re.findall(r'data-op="([a-z0-9-]+)"', html)))
        assert "breakglass-export" in offered and "capture" in offered
        assert html.count('class="how-link') == 1
        strip = html.split('class="att-filters"', 1)[1].split("</nav>", 1)[0]
        assert f'data-manual="{",".join(offered)}"' in strip
        assert "<span>How do these work?</span>" in strip
        assert 'data-manual="breakglass-export"' in one.split('class="att-filters"', 1)[1]

    def test_c901_a_link_names_its_operation_in_words_never_its_slug(self):
        """C901 (item 3): `op=` is drawn as "How does <op> work?"; a hyphenated page slug
        there read "How does show-commands work?"."""
        slugs = []
        for name, text in _templates().items():
            for m in re.finditer(r"how\(\s*'([a-z0-9-]+)'[^)]*?op='([^']*)'", text):
                if "-" in m.group(2) and m.group(2) == m.group(1):
                    slugs.append((name, m.group(2)))
        assert slugs == []

    def test_a_menu_loop_s_pages_exist(self):
        """The device page's Actions rows (their own fragment since C507) name their pages in a
        loop: each is a page."""
        text = _templates()["_actions_menu.html"]
        ops = re.findall(r"\('[^']+', '([a-z-]+)', '[^']+'\)", text)
        assert len(ops) >= 4      # capture, restore, rotate, persist (2026-10-03); removal and
        #                           seed stand alone, each held by the action test above
        assert unresolved([(o, "") for o in ops]) == []
        # One per card (C4738): the menu's one link names each loop's page too.
        assert set(ops) <= set(A.how_pages(text)), set(ops) - set(A.how_pages(text))

    def test_an_unlinked_action_is_found(self):
        planted = {"x.html": '<button type="button" class="btn btn-primary">Do it</button>'}
        assert A.problems(planted) and "Do it" in A.problems(planted)[0]
        marked = {"x.html": '<button class="btn" data-op="deploy">Go</button><p>x</p>'}
        assert "no how() link" in A.problems(marked)[0]
        wrong = {"x.html": "<button class=\"btn\" data-op=\"deploy\">Go</button>{{ how('restore') }}"}
        assert "links restore" in A.problems(wrong)[0]

    def test_the_rendered_page_draws_the_words_and_opens_the_panel(self):
        # The Devices page draws Add device whatever the store holds (Update's actions
        # depend on the updater's record, which an earlier test may leave).
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        html = _client().get("/v2/devices").get_data(as_text=True)
        links = [m.group(0) for m in re.finditer(r'<a class="how-link"[^>]*>.*?</a>', html, re.S)]
        worded = [l for l in links if "How does this work?</span>" in l]
        assert worded, links
        # Premise corrected (C4738, "One per card"): Add device's card offers onboarding and
        # adoption, so its one link opens the list of both.
        assert 'hx-get="/v2/help/panel?pages=onboard,adopt' in worded[0]
        assert 'x-on:click="openHelp"' in worded[0]
        # Pressed (C2364): the panel answers with the onboarding page's part.
        r = _client().get("/v2/help/onboard/panel")
        panel = r.get_data(as_text=True)
        assert r.status_code == 200 and 'href="/v2/help/onboard">Open in the manual' in panel
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'


# Today's onboarding wizard and pending banner, whose "How does this work?" links the class
# here held, left at 7.8 (2026-10-17, P7-25). v2's Add device… and each pending device's
# actions carry theirs (`test_the_rendered_page_draws_the_words_and_opens_the_panel` above,
# and the how() scan over every v2 template).


class TestTheIndexListsEverything:
    def test_every_page_is_in_the_index_and_today_s_app_is_marked(self):
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        slugs = {p["slug"] for g in manual.nav() for p in g["pages"]}
        assert slugs == {s for s, _t, _g, _f in manual.PAGES}
        assert manual.ON_TODAYS_APP <= slugs
        html = _client().get("/v2/help/onboard").get_data(as_text=True)
        nav = html.split('class="helpnav"', 1)[1].split("</nav>", 1)[0]
        assert nav.count("helpnav-mark") == len(manual.ON_TODAYS_APP)
        # Check drift was the marked anchor until today's Drift tab left (7.8, 2026-10-15): its
        # Check now is Settings › Installation › Diagnostics' (data-op="drift-check"). DHCP
        # was the marked anchor until the set emptied (P7-19, 2026-10-15).
        assert not re.search(r"DHCP</span><span class=\"helpnav-mark\"", nav)
        assert not re.search(r"Check drift</span><span class=\"helpnav-mark\"", nav)
        assert not re.search(r"Onboard a device</span><span class=\"helpnav-mark\"", nav)
        assert not re.search(r"Update the app</span><span class=\"helpnav-mark\"", nav)
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_a_page_in_the_set_is_marked(self, monkeypatch):
        """The mark still draws, now the set is empty (P7-19): a page planted in it is
        marked in the index, and only that page."""
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        monkeypatch.setattr(manual, "ON_TODAYS_APP", frozenset(("dhcp",)))
        html = _client().get("/v2/help/onboard").get_data(as_text=True)
        nav = html.split('class="helpnav"', 1)[1].split("</nav>", 1)[0]
        assert nav.count("helpnav-mark") == 1
        assert re.search(r"DHCP</span><span class=\"helpnav-mark\"", nav)
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_no_screen_marked_as_today_s_app_is_a_v2_sidebar_destination(self):
        """Logs and DHCP stayed marked after their v2 screens were built (P7-19, 2026-10-15):
        the check below reads operations' controls, and a screen has none. A Screens page
        whose sidebar item v2 draws is on v2."""
        # Premise corrected (C4452, docs/UX_FORK.md): a destination's pages are drawn beneath
        # it on its own pages, so the sidebar is read on each destination's page.
        from tests.test_invalidation_map import _wrote
        kept = _wrote()
        drawn = set()
        for path in ("/v2/", "/v2/devices", "/v2/incidents", "/v2/monitoring", "/v2/intent",
                     "/v2/dhcp", "/v2/settings"):
            side = _client().get(path).get_data(as_text=True)
            side = side[side.index('<nav class="sidebar"'):]
            side = side[:side.index("</nav>")]
            drawn |= set(re.findall(r"<span[^>]*>([^<]+)</span>", side))
        on_v2 = {slug for label, slug in manual.SCREENS.items() if label in drawn}
        assert len(on_v2) >= 10 and {"logs", "dhcp"} <= on_v2, sorted(on_v2)
        assert not manual.ON_TODAYS_APP & on_v2, sorted(manual.ON_TODAYS_APP & on_v2)
        assert _wrote() == kept, 'reading the manual wrote the store or started a job'

    def test_no_page_marked_as_today_s_app_has_a_v2_control(self):
        """C644: a page leaves ON_TODAYS_APP in the commit that builds its v2 control; twelve
        stayed marked after their screens were built. The property is the control itself."""
        folder = os.path.join(ROOT, "templates", "v2")
        text = "".join(open(os.path.join(folder, n), encoding="utf-8").read()
                       for n in sorted(os.listdir(folder)) if n.endswith(".html"))
        ops = set(re.findall(r'data-op="([a-z0-9-]+)"', text))
        assert len(ops) >= 20, sorted(ops)      # the floor: the scan reads the controls
        assert {"onboard", "adopt", "deploy"} <= ops
        assert not manual.ON_TODAYS_APP & ops, sorted(manual.ON_TODAYS_APP & ops)
