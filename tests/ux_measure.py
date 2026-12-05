"""The UX fork's assessment (C4452, docs/UX_FORK.md step 13): every page measured as a person
meets it, so the fork and main can be compared by the same numbers the interface proposal
measured on 2026-12-02 (words, controls, height, and whether a page opens with a picture).

A measurement, not a check, so not a test module: pytest collects it only when it is named
(``python -m pytest tests/ux_measure.py``, unconfined, for Firefox), and it fails unless
``NMAS_UX_MEASURE`` names the folder it writes ``measures.json`` and a full-page shot of each
page to. It never skips: the gate and CI refuse a skip no declared reason covers
(tests/skip_reasons.py). The pages are the browser layout
test's list, every address either sidebar links to (each destination opened, so its sub-items
show), and every tab those pages and a device's page link to. The same file is run on the fork
and on a worktree of main, each on the browser layout test's planted lab (r2 and r6), at 1280 px,
and the two files are compared (docs/UX_FORK_ASSESSMENT.md). It asserts only that it measured:
every page answered, and the floors below.

What each number is, the same on both sides:
- words: the words of the page's main region (`main#main`, its `innerText`), the sidebar and
  top bar excluded;
- controls: the visible buttons, fields, menus, `a.btn` links and disclosures (`summary`) in
  the main region;
- height: the document's scroll height at 1280 px wide, in CSS pixels;
- picture first: an `svg`, `canvas` or `img` at least 300 by 100 px whose top is within the
  first screen (900 px);
- per page as well, the address it ended at after redirects, and its status.
And once: the sidebar's top-level items, the top bar's visible controls, and a device's tabs.
"""

import base64
import json
import os
import re
import urllib.error
import urllib.request

from tests.test_profile_apply import lab  # noqa: F401 (the fixture)
from tests.test_v2_layout_in_a_browser import PAGES, served  # noqa: F401 (the fixture)

OUT = os.environ.get("NMAS_UX_MEASURE", "")
#: The other side's measures.json, when given: its pages are measured here too, so each page
#: is measured on both sides whichever sidebar links to it.
ALSO = os.environ.get("NMAS_UX_MEASURE_ALSO", "")

MEASURE = """
var main = document.querySelector('main#main') || document.body;
var vis = el => el.checkVisibility ? el.checkVisibility() : !!el.offsetParent;
var words = (main.innerText || '').split(/\\s+/).filter(w => /\\w/.test(w)).length;
var controls = [...main.querySelectorAll(
  'button, input:not([type=hidden]), select, textarea, a.btn, summary')].filter(vis).length;
var pic = [...main.querySelectorAll('svg, canvas, img')].some(e => {
  var r = e.getBoundingClientRect();
  return vis(e) && r.width >= 300 && r.height >= 100 && r.top + window.scrollY < 900; });
return {words: words, controls: controls, pic: pic,
        height: document.documentElement.scrollHeight,
        at: location.pathname + location.search, title: document.title};
"""

ONCE = """
var vis = el => el.checkVisibility ? el.checkVisibility() : !!el.offsetParent;
var top = document.querySelector('header.topbar');
var at = a => { var u = new URL(a.href); return u.pathname + u.search; };
return {sidebar: [...document.querySelectorAll('.sidebar a.nav-item:not(.nav-sub)')]
          .filter(vis).map(a => a.textContent.trim()),
        topbar: top ? [...top.querySelectorAll('a, button, select, input, summary')]
          .filter(vis).length : null,
        links: [...document.querySelectorAll('.sidebar a.nav-item')].map(at),
        tabs: [...document.querySelectorAll('main#main [role=tablist] a, main#main .tabs a, '
          + 'main#main .set-menu a, main#main .topo-tabs a')].map(at)};
"""


def _status(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def _slug(path):
    return re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") or "root"


def test_measure_every_page(served):  # noqa: F811
    assert OUT, "a measurement: NMAS_UX_MEASURE names the folder it writes to"
    srv, b = served
    os.makedirs(OUT, exist_ok=True)
    b._call("POST", f"/session/{b.session}/window/rect", {"width": 1280, "height": 900})
    b.go(srv.url("/v2/"))
    once = b.js(ONCE)
    links = set(once["links"])
    # Each destination's sub-items appear only while it is open: open each, collect again.
    # Each page's own tabs too (a page's tab row or Settings' menu), one level deep, the device's included.
    for href in list(once["links"]) + ["/v2/device/r2"]:
        b.go(srv.url(href))
        seen = b.js(ONCE)
        links |= set(seen["links"]) | set(seen["tabs"])
    for href in sorted(h for h in links if h):
        b.go(srv.url(href))
        links |= set(b.js(ONCE)["tabs"])
    b.go(srv.url("/v2/device/r2"))
    once["device_tabs"] = b.js(
        "return [...document.querySelectorAll('.tabs[role=tablist] a, .tabs[role=tablist] "
        "button')].filter(e => e.checkVisibility()).map(e => e.textContent.trim())")
    if ALSO:
        with open(ALSO, encoding="utf-8") as fh:
            links |= set(json.load(fh)["pages"])
    pages = list(dict.fromkeys(PAGES + sorted(h for h in links if h and h.startswith("/v2"))))
    got = {}
    for path in pages:
        status = _status(srv.url(path))
        b.go(srv.url(path))
        m = b.js(MEASURE)
        m["status"] = status
        png = b._call("GET", f"/session/{b.session}/moz/screenshot/full")
        with open(os.path.join(OUT, _slug(path) + ".png"), "wb") as fh:
            fh.write(base64.b64decode(png))
        got[path] = m
    once.pop("links"); once.pop("tabs")
    with open(os.path.join(OUT, "measures.json"), "w", encoding="utf-8") as fh:
        json.dump({"once": once, "pages": got}, fh, indent=1, sort_keys=True)
    # Floors: the walk reached the pages it names, and they drew.
    assert len(got) >= 40 and once["sidebar"], (len(got), once)
    assert sum(1 for m in got.values() if m["status"] == 200 and m["words"] > 20) >= 30, got
