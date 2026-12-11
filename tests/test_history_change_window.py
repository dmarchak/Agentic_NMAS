"""C1759: a commit's "Show the change" window on History never widens the page.

The change is drawn into a span among the opened row's links (`.tl-links`, a wrapping flex
row), and a flex item grows to its content: a diff with one line longer than the row pushed the
whole page sideways, as the AI call's window had (15.14, 10,634 px). Measured 2026-12-11 on the
NMAS host through the masked reader: the lab's goldens hold lines of about 126 characters (a
call-home comment), about 900 px in the diff's 12 px monospace, past the row at a phone's width.
The window takes its own full line under the row's links and keeps the diff's lines whole,
scrolling inside its box (`.tl-window`, as the AI call's window does).

In a real browser at 1280 px, on a network made by the real seed path and a commit holding a
line of 400 characters: the change opens, the page is no wider than the window, and the diff
box itself scrolls sideways (its line kept whole, never wrapped).
"""
import pytest

from tests.test_network_born_a_repository import _seed, _sh, store  # noqa: F401

LONG = "! " + "x" * 398


def test_a_long_line_in_a_commit_s_change_scrolls_inside_its_box_never_the_page(store):  # noqa: F811
    from tests import browser
    if not browser.available()[0]:
        pytest.skip(browser.available()[1])
    r = _seed(store, "Default")
    assert r.status_code == 200, r.get_data(as_text=True)[:400]
    repo = store["data"] / "lists" / "default" / "config_repo"
    (repo / "templates" / "long_line.j2").write_text(LONG + "\n", encoding="utf-8")
    assert _sh(repo, "add", "templates/long_line.j2")[0] == 0
    assert _sh(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit",
               "-qm", "template: one long line")[0] == 0
    sha = _sh(repo, "rev-parse", "HEAD")[1]
    assert len(sha) == 40, sha

    import app as A
    button = f"button[hx-get*='/v2/history/commit/{sha}']"
    with browser.Served(A.app) as srv, browser.Browser() as b:
        try:
            b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 1000})
            b.go(srv.url("/v2/history?since="))
            b.wait_for(f"return !!document.querySelector({button!r})", 20)
            b.js(f"var x = document.querySelector({button!r});"
                 " var d = x.closest('details'); if (d) { d.open = true; }"
                 " x.scrollIntoView({block: 'center'})")
            b.wait_for(f"var x = document.querySelector({button!r});"
                       " return !!(x && x['htmx-internal-data'])", 15)
            b.click(button)
            b.wait_for("return Array.from(document.querySelectorAll('pre.hist-diff'))"
                       f".some(function (p) {{ return p.textContent.indexOf({LONG[:40]!r}) >= 0; }})",
                       20)
            got = b.js(
                "var p = Array.from(document.querySelectorAll('pre.hist-diff')).filter("
                f"function (p) {{ return p.textContent.indexOf({LONG[:40]!r}) >= 0; }})[0];"
                " return [document.documentElement.scrollWidth, window.innerWidth,"
                " p.scrollWidth, p.clientWidth, getComputedStyle(p).whiteSpace]")
            page, inner, box_scroll, box_width, space = got
            assert page <= inner + 1, (
                f"the opened change widened the page to {page} px in a {inner} px window")
            assert box_scroll > box_width, (
                f"the diff box does not scroll: its content {box_scroll} px in {box_width} px")
            assert space == "pre", f"the diff's lines are wrapped ({space}), not kept whole"
        finally:
            b.go("about:blank")
            browser.close_socketio_sessions()
